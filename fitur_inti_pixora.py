import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
from io import BytesIO
import os
from fitur_tambahan import FiturTambahan

#MEMBUAT CLASS
class CoreFeatures(FiturTambahan):
    def __init__(self, parent):

        self.parent = parent

        self.image_path = None
        self.original_image = None
        self.compressed_data = None
        self.compression_level = 60
        self.output_format = "Asli"

        self.original_size = 0
        self.compressed_size = 0

        self.image_format = None

#MEMILIH IMAGE
    def load_image(self, file_path):
        try:
            image = Image.open(file_path)

            if image.format not in ("JPEG", "PNG", "WEBP"):
                raise ValueError("Format gambar tidak didukung!")

            self.image_path = file_path
            self.original_image = image.copy()
            self.image_format = image.format
            self.original_size = os.path.getsize(file_path)

            self.compressed_data = None
            self.compressed_size = 0

            return True

        except Exception as e:
            messagebox.showerror("Error", str(e))
            return False

#COMPRESS IMAGE
    
    def compress_image(self):
        if self.original_image is None:
            return None

        image = self.original_image.copy()
        output_format = self.output_format
        output = BytesIO()

        # Mengatur format gambar
        if output_format == "Asli":
            output_format = self.image_format

        # Mengubah Compression Level menjadi kualitas
        quality = 100 - self.compression_level

        if output_format == "JPEG":
            if image.mode not in ("RGB", "L"):
                image = image.convert("RGB")

            image.save(output, format="JPEG", quality=quality, optimize=True)

        elif output_format == "WEBP":
            image.save(output, format="WEBP",  quality=quality, method=4)

        elif output_format == "PNG":
            compress_level = round(self.compression_level * 9 / 100)

            image.save(output, format="PNG", optimize=True, compress_level=compress_level)
            
        self.compressed_data = output.getvalue()
        self.compressed_size = len(self.compressed_data)

        # Memastikan ukuran hasil kompresi lebih kecil
        if self.compressed_size >= self.original_size:
            self.compressed_data = None
            self.compressed_size = 0
            messagebox.showwarning("Kompresi Gagal", "Ukuran gambar tidak dapat diperkecil. Coba format lain.")
            return None

        return self.compressed_data


#FITUR DOWNLOAD IMAGE
    def download_image(self, save_path):
        if self.compressed_data is None:
            messagebox.showwarning("Peringatan","Kompres gambar terlebih dahulu!")
            return False

        try:
            with open(save_path, "wb") as file:
                file.write(self.compressed_data)
            messagebox.showinfo("Berhasil", "Gambar berhasil disimpan!")
            return True

        except Exception as e:
            messagebox.showerror("Error", f"Gagal menyimpan gambar: {e}")
            return False
