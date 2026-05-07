from django.shortcuts import render, redirect
from django.contrib.auth import logout
from .models import LicenciaSoftware
from django.db import OperationalError


class ControlLicenciaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # 1. RUTAS QUE NUNCA SE BLOQUEAN
        rutas_libres = ('/admin', '/renovar', '/pago-exitoso', '/pagos/webhook',
                        '/licencia-expirada', '/accounts/login', '/static', '/media')
        
        if any(request.path.startswith(r) for r in rutas_libres):
            return self.get_response(request)

        # 2. OBTENER LICENCIA (con manejo de error si la tabla no existe aún)
        try:
            licencia = LicenciaSoftware.objects.first()
        except OperationalError:
            # La tabla todavía no existe (primera migración), permitir paso
            return self.get_response(request)

        # 3. VERIFICAR ESTADO
        if not licencia or not licencia.esta_vigente():
            if request.user.is_authenticated and request.user.username != 'EMMANUELPEREZ18':
                logout(request)
            
            fecha_vencimiento = licencia.fecha_vencimiento if licencia else None
            return render(request, 'gestion/licencia_expirada.html', {'fecha': fecha_vencimiento})

        return self.get_response(request)
