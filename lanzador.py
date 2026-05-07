import os
import sys
import webbrowser
from threading import Timer
from django.core.management import execute_from_command_line

def open_browser():
    # Abre el navegador automáticamente en la dirección local
    webbrowser.open_new('http://127.0.0.1:8000/')

if __name__ == "__main__":
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings') # Reemplaza 'tu_proyecto' por el nombre de tu carpeta de configuración
    Timer(1.5, open_browser).start()
    execute_from_command_line([sys.argv[0], 'runserver', '--noreload'])