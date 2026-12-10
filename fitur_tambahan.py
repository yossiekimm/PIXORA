class FiturTambahan:
    DEFAULT_LEVEL = 60

    def on_level_change(self, value):
        if self.original_image is None:
            return

        self.compression_level = int(float(value))
        self.compress_image()

    def reset_image(self):
        if self.original_image is None:
            return

        self.compression_level = self.DEFAULT_LEVEL
        self.compress_image()