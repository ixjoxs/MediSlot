"""
Main Entry Point for MediSlot
-----------------------------
Run: python app.py
"""

from ui.main_ui import build_app

if __name__ == "__main__":
    app = build_app()
    app.launch()
