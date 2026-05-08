import sys
import logging
from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def main():
    app = QApplication(sys.argv)
    
    # Optional: Apply a simple dark style if desired, though standard PyQt style is fine for now
    app.setStyle('Fusion')
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
