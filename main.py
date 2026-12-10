from fitur_design_pixora import App
from fitur_inti_pixora import CoreFeatures

if __name__ == "__main__":
    app = App()
    app.core = CoreFeatures(app)
    app.mainloop()