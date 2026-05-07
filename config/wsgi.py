import os
from django.core.wsgi import get_wsgi_application

# Ajuste para que busque la configuración en la carpeta 'config'
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()