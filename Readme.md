# Image Recovery from Flash Disk using File Carving

Project ini merupakan program sederhana untuk melakukan recovery gambar yang sudah dihapus permanen dari flash disk tanpa menggunakan software recovery pihak ketiga. Program ini dibuat menggunakan Python dan menerapkan metode file carving, yaitu teknik mencari dan mengambil kembali file berdasarkan pola byte tertentu pada data mentah penyimpanan.

Program membaca flash disk secara langsung sebagai raw binary data, lalu mencari tanda awal dan akhir dari file gambar seperti JPG, PNG, GIF, BMP, dan WebP. Jika pola file ditemukan, program akan menyalin byte tersebut dan menyimpannya kembali sebagai file gambar baru.

## Tujuan Project

Tujuan dari project ini adalah untuk memahami bagaimana proses recovery file bekerja secara dasar setelah sebuah file dihapus dari media penyimpanan. Dalam banyak kasus, saat file dihapus permanen, data asli dari file tersebut tidak langsung hilang. Sistem file biasanya hanya menandai area penyimpanan sebagai ruang kosong yang dapat digunakan kembali. Selama area tersebut belum tertimpa data baru, file masih memiliki kemungkinan untuk dipulihkan.

## Fitur

Program ini memiliki beberapa fitur utama:

* Membaca flash disk secara langsung dalam mode raw binary.
* Melakukan recovery gambar tanpa Recycle Bin atau software recovery tambahan.
* Mendukung beberapa format gambar:

  * JPG / JPEG
  * PNG
  * GIF
  * BMP
  * WebP
* Menggunakan metode file carving berdasarkan file signature.
* Membaca data dalam chunk agar lebih efisien terhadap penggunaan memori.
* Menyimpan hasil recovery ke folder output yang ditentukan.
* Memiliki batas maksimum ukuran file untuk menghindari false positive.
* Mengabaikan kandidat file yang tidak valid.

## Cara Kerja Program

Program bekerja dengan membaca isi flash disk sebagai deretan byte mentah. Setelah itu, program mencari file signature atau magic bytes dari format gambar tertentu.

Contoh signature:

| Format | Signature Awal            | Penanda Akhir / Ukuran       |
| ------ | ------------------------- | ---------------------------- |
| JPG    | `FF D8 FF`                | `FF D9`                      |
| PNG    | `89 50 4E 47 0D 0A 1A 0A` | `IEND` chunk                 |
| GIF    | `GIF87a` atau `GIF89a`    | Trailer `3B`                 |
| BMP    | `BM`                      | Ukuran file dari header BMP  |
| WebP   | `RIFF....WEBP`            | Ukuran file dari header RIFF |

Setelah menemukan signature awal, program akan menentukan panjang file. Untuk JPG, PNG, dan GIF, program mencari penanda akhir file. Untuk BMP dan WebP, program membaca informasi ukuran file yang tersimpan di header. Setelah panjang file diketahui, byte dari awal sampai akhir file akan disimpan sebagai file baru di folder output.

Secara sederhana, alurnya adalah:

```txt
Buka flash disk sebagai raw binary data
↓
Baca data per chunk
↓
Cari signature awal gambar
↓
Jika ditemukan, tentukan akhir atau ukuran file
↓
Salin byte file tersebut
↓
Simpan sebagai file gambar baru
```

## Mengapa File yang Dihapus Bisa Direcover?

Saat sebuah file dihapus permanen dari flash disk, sistem file biasanya tidak langsung menghapus seluruh isi file dari penyimpanan. Sistem hanya menghapus referensi file dari daftar file atau menandai ruang tersebut sebagai kosong. Data asli masih dapat berada di flash disk sampai akhirnya tertimpa oleh data baru.

Karena itu, program ini tidak mencari file berdasarkan nama file atau folder. Program langsung membaca isi flash disk dan mencari pola byte yang menunjukkan keberadaan file gambar.

## Fail-safe yang Digunakan

Program ini memiliki beberapa mekanisme fail-safe:

1. **Read-only Access**
   Program membuka flash disk dalam mode read binary (`rb`), sehingga program hanya membaca data dan tidak menulis langsung ke flash disk.

2. **Output Disimpan di Folder Lain**
   Hasil recovery sebaiknya disimpan di komputer, bukan di flash disk yang sedang dipulihkan. Hal ini mencegah data lama tertimpa oleh file hasil recovery.

3. **Chunk Reading**
   Program membaca data dalam potongan kecil atau chunk, misalnya beberapa MB dalam sekali baca. Ini membuat program lebih hemat memori dibandingkan membaca seluruh isi flash disk sekaligus.

4. **Tail Buffer Protection**
   Program menyimpan sedikit byte dari akhir chunk sebelumnya agar signature file tidak terlewat jika terpotong di antara dua chunk.

5. **Validasi Header**
   Untuk format seperti BMP dan WebP, program membaca informasi ukuran dari header dan memeriksa apakah nilainya masuk akal.

6. **Maximum File Size Limit**
   Program memiliki batas maksimum ukuran file. Jika kandidat file terlalu besar, program akan menganggapnya sebagai kemungkinan false positive dan melewatinya.

## Kebutuhan Sistem

* Python 3.x
* Flash disk sebagai media uji
* Akses administrator untuk membaca raw device di Windows

Program ini hanya menggunakan library bawaan Python, sehingga tidak membutuhkan instalasi package tambahan.

## Cara Penggunaan

### 1. Siapkan Flash Disk

Gunakan flash disk kosong atau flash disk khusus untuk percobaan. Masukkan satu atau beberapa gambar ke dalam flash disk, lalu hapus secara permanen.

Pada Windows, file dapat dihapus permanen dengan:

```txt
Shift + Delete
```

Atau melalui Command Prompt:

```bat
del /f E:\nama_file.jpg
```

Setelah file dihapus, jangan menambahkan file baru ke flash disk agar data lama tidak tertimpa.

### 2. Jalankan Program

Contoh penggunaan di Windows:

```powershell
python recover_images.py --device "\\.\E:" --out "$env:USERPROFILE\Desktop\recovered_usb"
```

Keterangan:

* `--device "\\.\E:"` adalah lokasi raw device flash disk. Ganti `E:` sesuai drive letter flash disk.
* `--out` adalah folder tempat menyimpan hasil recovery.

Contoh penggunaan di Linux:

```bash
sudo python3 recover_images.py --device /dev/sdb1 --out ~/recovered_usb
```

Pastikan device path sesuai dengan flash disk yang digunakan.

## Contoh Output

Jika program berhasil menemukan file gambar, hasilnya akan terlihat seperti:

```txt
[INFO] Reading raw device: \\.\E:
[INFO] Output folder: C:\Users\User\Desktop\recovered_usb
[INFO] Supported: JPG, PNG, GIF, BMP, WebP

[SAVED] recovered_001.jpg (245678 bytes)
[SAVED] recovered_002.png (390120 bytes)

[DONE]
Recovered files: 2
Skipped false candidates: 0
```

File hasil recovery akan tersimpan di folder output, misalnya:

```txt
recovered_001.jpg
recovered_002.png
```

## Batasan Program

Program ini memiliki beberapa batasan:

* Recovery hanya berhasil jika data file belum tertimpa oleh data baru.
* Program lebih cocok untuk file yang tersimpan secara berurutan atau tidak terfragmentasi.
* Jika file terfragmentasi, hasil recovery bisa rusak atau tidak lengkap.
* Program hanya mendukung format gambar yang sudah ditambahkan signature-nya.
* Program tidak mengembalikan nama file asli.
* Program tidak membaca struktur file system seperti FAT32, exFAT, atau NTFS secara detail.

## Kesimpulan

Project ini menunjukkan konsep dasar file recovery menggunakan metode file carving. Program tidak bergantung pada Recycle Bin atau software recovery eksternal. Dengan membaca flash disk sebagai raw binary data dan mencari file signature, program dapat menemukan kembali file gambar yang sudah dihapus selama data aslinya belum tertimpa.

Metode ini sederhana, tetapi cukup efektif untuk demonstrasi dasar digital forensics dan pemulihan data pada media penyimpanan seperti flash disk.
