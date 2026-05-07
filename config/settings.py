"""
Django settings for ProyectoLavadero (Aquatus Prime)
"""

from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

# FIX: Se eliminó verificar_licencia() desde settings.py
# La licencia ahora se valida SOLO en el middleware (ControlLicenciaMiddleware)
# Tener el sys.exit() en settings causaba que el servidor fallara al arrancar
# si la fecha del servidor no coincidía. El middleware es la forma correcta.
LICENCIA_AUTORIZADA = "00SN40654"

# --- 2. CONFIGURACIÓN DE SEGURIDAD ---
SECRET_KEY = 'django-insecure-b6-0*=hg$^@-toi(nw$ud#5dzq*(3(5y07t3@9x*adhui2h@8#'

DEBUG = True

ALLOWED_HOSTS = [
    'monicaperez.pythonanywhere.com',
    'localhost',
    '127.0.0.1',
    '100.126.214.32',
    '.tailscale.net',
    '*'
]

# --- 3. APLICACIONES INSTALADAS ---
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django_bootstrap5',
    'gestion', 
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # FIX: el middleware de licencia va DESPUÉS de los middlewares de auth/session
    'gestion.middleware.ControlLicenciaMiddleware',
]

ROOT_URLCONF = 'config.urls'

# --- 4. PLANTILLAS ---
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [
            os.path.join(BASE_DIR, 'templates'),
            os.path.join(BASE_DIR, 'gestion', 'templates'),
            os.path.join(BASE_DIR, 'gestion', 'templates', 'gestion'),
        ],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# --- 5. BASE DE DATOS ---
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# --- 6. VALIDACIÓN DE CONTRASEÑAS ---
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# --- 7. INTERNACIONALIZACIÓN ---
LANGUAGE_CODE = 'es-co'
TIME_ZONE = 'America/Bogota'
USE_I18N = True
USE_TZ = True

# --- 8. ARCHIVOS ESTÁTICOS ---
STATIC_URL = '/static/'
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# --- 9. ARCHIVOS MULTIMEDIA ---
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# --- 10. ACCESO Y REDIRECCIÓN ---
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = 'login_success'
LOGOUT_REDIRECT_URL = 'home'

CSRF_TRUSTED_ORIGINS = [
    'https://perezsandoval.tail90367b.ts.net',
]

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
USE_X_FORWARDED_PORT = True
