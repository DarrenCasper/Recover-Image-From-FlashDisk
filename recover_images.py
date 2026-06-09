import argparse
import os
import struct
import sys

MAX_DEFAULT_MB = 50
CHUNK_SIZE = 4 * 1024 * 1024
KEEP_TAIL = 64

NEED_MORE = "NEED_MORE"
INVALID = "INVALID"

START_SIGNATURES = [
    ("jpg", b"\xff\xd8\xff"),
    ("png", b"\x89PNG\r\n\x1a\n"),
    ("gif", b"GIF87a"),
    ("gif", b"GIF89a"),
    ("bmp", b"BM"),
    ("webp", b"RIFF"),
]


def find_next_signature(buffer: bytes):
    candidates = []

    for ext, sig in START_SIGNATURES:
        index = buffer.find(sig)
        if index != -1:
            candidates.append((index, ext, sig))

    if not candidates:
        return None

    return min(candidates, key=lambda item: item[0])


def get_jpg_length(buffer: bytes):
    end = buffer.find(b"\xff\xd9", 3)
    if end == -1:
        return NEED_MORE
    return end + 2


def get_png_length(buffer: bytes):
    end_marker = b"\x00\x00\x00\x00IEND\xaeB`\x82"
    end = buffer.find(end_marker)
    if end == -1:
        return NEED_MORE
    return end + len(end_marker)


def skip_gif_subblocks(buffer: bytes, pos: int):
    while True:
        if pos >= len(buffer):
            return NEED_MORE

        block_size = buffer[pos]
        pos += 1

        if block_size == 0:
            return pos

        if pos + block_size > len(buffer):
            return NEED_MORE

        pos += block_size


def get_gif_length(buffer: bytes):
    if len(buffer) < 13:
        return NEED_MORE

    if not (buffer.startswith(b"GIF87a") or buffer.startswith(b"GIF89a")):
        return INVALID

    pos = 13

    packed_field = buffer[10]
    has_global_color_table = packed_field & 0b10000000

    if has_global_color_table:
        color_table_size = 3 * (2 ** ((packed_field & 0b00000111) + 1))
        pos += color_table_size

    while True:
        if pos >= len(buffer):
            return NEED_MORE

        block_id = buffer[pos]
        pos += 1

        # GIF trailer: end of file
        if block_id == 0x3B:
            return pos

        # Extension block
        elif block_id == 0x21:
            if pos >= len(buffer):
                return NEED_MORE

            # Skip extension label
            pos += 1

            new_pos = skip_gif_subblocks(buffer, pos)
            if new_pos == NEED_MORE:
                return NEED_MORE
            pos = new_pos

        # Image descriptor
        elif block_id == 0x2C:
            if pos + 9 > len(buffer):
                return NEED_MORE

            packed = buffer[pos + 8]
            pos += 9

            has_local_color_table = packed & 0b10000000
            if has_local_color_table:
                local_color_table_size = 3 * (2 ** ((packed & 0b00000111) + 1))
                pos += local_color_table_size

            if pos >= len(buffer):
                return NEED_MORE

            # Skip LZW minimum code size
            pos += 1

            new_pos = skip_gif_subblocks(buffer, pos)
            if new_pos == NEED_MORE:
                return NEED_MORE
            pos = new_pos

        # Some GIFs may have padding byte
        elif block_id == 0x00:
            continue

        else:
            return INVALID


def get_bmp_length(buffer: bytes):
    if len(buffer) < 54:
        return NEED_MORE

    if not buffer.startswith(b"BM"):
        return INVALID

    file_size = struct.unpack("<I", buffer[2:6])[0]
    pixel_offset = struct.unpack("<I", buffer[10:14])[0]

    if file_size < 54:
        return INVALID

    if pixel_offset >= file_size:
        return INVALID

    return file_size


def get_webp_length(buffer: bytes):
    if len(buffer) < 12:
        return NEED_MORE

    if not buffer.startswith(b"RIFF"):
        return INVALID

    if buffer[8:12] != b"WEBP":
        return INVALID

    riff_size = struct.unpack("<I", buffer[4:8])[0]
    total_size = riff_size + 8

    if total_size < 12:
        return INVALID

    return total_size


def get_file_length(ext: str, buffer: bytes):
    if ext == "jpg":
        return get_jpg_length(buffer)

    if ext == "png":
        return get_png_length(buffer)

    if ext == "gif":
        return get_gif_length(buffer)

    if ext == "bmp":
        return get_bmp_length(buffer)

    if ext == "webp":
        return get_webp_length(buffer)

    return INVALID


def carve_images(device_path: str, output_dir: str, max_file_size: int):
    os.makedirs(output_dir, exist_ok=True)

    buffer = b""
    recovered_count = 0
    skipped_count = 0

    print(f"[INFO] Reading raw device: {device_path}")
    print(f"[INFO] Output folder: {output_dir}")
    print("[INFO] Supported: JPG, PNG, GIF, BMP, WebP\n")

    try:
        with open(device_path, "rb", buffering=0) as disk:
            while True:
                chunk = disk.read(CHUNK_SIZE)

                if not chunk and not buffer:
                    break

                buffer += chunk

                while True:
                    hit = find_next_signature(buffer)

                    if hit is None:
                        if len(buffer) > KEEP_TAIL:
                            buffer = buffer[-KEEP_TAIL:]
                        break

                    index, ext, sig = hit

                    # Remove unrelated bytes before the possible file start
                    if index > 0:
                        buffer = buffer[index:]

                    file_length = get_file_length(ext, buffer)

                    if file_length == INVALID:
                        # False signature, skip 1 byte and keep scanning
                        buffer = buffer[1:]
                        skipped_count += 1
                        continue

                    if file_length == NEED_MORE:
                        if len(buffer) > max_file_size:
                            print(f"[SKIPPED] Possible {ext.upper()} exceeded max size limit.")
                            buffer = buffer[1:]
                            skipped_count += 1
                            continue

                        # Need to read more chunks
                        break

                    if file_length > max_file_size:
                        print(f"[SKIPPED] Possible {ext.upper()} too large: {file_length} bytes")
                        buffer = buffer[1:]
                        skipped_count += 1
                        continue

                    if len(buffer) < file_length:
                        # We found the size, but the complete file is not loaded yet
                        break

                    recovered_count += 1
                    output_path = os.path.join(
                        output_dir,
                        f"recovered_{recovered_count:03d}.{ext}"
                    )

                    with open(output_path, "wb") as output_file:
                        output_file.write(buffer[:file_length])

                    print(f"[SAVED] {output_path} ({file_length} bytes)")

                    # Continue scanning after the recovered file
                    buffer = buffer[file_length:]

                if not chunk:
                    break

        print("\n[DONE]")
        print(f"Recovered files: {recovered_count}")
        print(f"Skipped false candidates: {skipped_count}")

    except PermissionError:
        print("[ERROR] Permission denied.")
        print("Run terminal as Administrator on Windows, or use sudo on Linux.")
        sys.exit(1)

    except FileNotFoundError:
        print("[ERROR] Device path not found.")
        print("Check your flash disk drive letter or device path.")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Recover deleted image files from a raw flash disk using file carving."
    )

    parser.add_argument(
        "--device",
        required=True,
        help=r"Raw device path, example Windows: \\.\E: or Linux: /dev/sdb1"
    )

    parser.add_argument(
        "--out",
        required=True,
        help="Output folder on your computer, not on the flash disk."
    )

    parser.add_argument(
        "--max-mb",
        type=int,
        default=MAX_DEFAULT_MB,
        help="Maximum recovered file size in MB. Default: 50 MB."
    )

    args = parser.parse_args()

    carve_images(
        device_path=args.device,
        output_dir=args.out,
        max_file_size=args.max_mb * 1024 * 1024
    )


if __name__ == "__main__":
    main()