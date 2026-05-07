#!/usr/bin/env python
import os
import sys

def main():
    # Indica a Python que busque en la carpeta actual
    path_proyecto = os.path.dirname(os.path.abspath(__file__))
    if path_proyecto not in sys.path:
        sys.path.insert(0, path_proyecto)

    # AJUSTE QUIRÚRGICO: La ruta correcta es carpeta 'config' punto archivo 'settings'
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "No se pudo importar Django. Asegúrate de que esté instalado."
        ) from exc
    execute_from_command_line(sys.argv)

if __name__ == '__main__':
    main()