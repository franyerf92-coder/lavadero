from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from gestion import views

urlpatterns = [
    # --- 1. ADMINISTRACIÓN Y ACCESO ---
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path('login-success/', views.login_success, name='login_success'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('', views.home, name='home'),

    # --- 2. GESTIÓN DE PERSONAL ---
    path('empleados/', views.lista_empleados, name='lista_empleados'),
    path('empleados/nuevo/', views.crear_empleado, name='crear_empleado'),
    path('empleados/perfil/<int:empleado_id>/', views.perfil_empleado, name='perfil_empleado'),
    path('nomina/generar/', views.generar_nomina, name='generar_nomina'),
    path('exportar-personal/', views.exportar_personal_excel, name='exportar_personal_excel'),

    # --- 3. OPERACIONES (CAJA Y PATIO) ---
    path('caja/', views.panel_caja, name='caja'),
    path('caja/ticket/<int:orden_id>/', views.imprimir_ticket, name='imprimir_ticket'),
    path('guardar-venta/', views.guardar_venta, name='guardar_venta'),
    path('lavador/', views.panel_lavador, name='panel_lavador'),
    path('lavador/listo/<int:orden_id>/', views.marcar_listo, name='marcar_listo'),
    path('reportar-dano/<int:orden_id>/', views.reportar_dano, name='reportar_dano'),

    # --- 4. CLIENTES Y QR ---
    path('pedido/', views.pedido_cliente, name='pedido_cliente'),
    path('confirmacion/', views.confirmacion, name='confirmacion'),
    path('calificar/', views.calificar_atencion, name='calificar'),
    path('enviar-recibo/<int:orden_id>/', views.enviar_recibo_whatsapp, name='enviar_recibo'),

    # --- 5. REPORTES Y LICENCIA ---
    path('admin-reporte/', views.reporte_diario, name='reporte_diario'),
    path('admin-resenas/', views.ver_calificaciones, name='ver_resenas'),
    # FIX: la URL del excel usaba 'descargar_reporte_excel' pero exportar_excel_contador era la vista completa
    path('exportar-excel/', views.exportar_excel_contador, name='descargar_reporte_excel'),
    path('renovar/<str:plan_id>/', views.iniciar_pago_licencia, name='iniciar_pago'),
    path('pago-exitoso/', views.pago_exitoso, name='pago_exitoso'),
    # FIX: faltaba la ruta del webhook de MercadoPago
    path('pagos/webhook/', views.mercado_pago_webhook, name='mercado_pago_webhook'),
    # FIX: faltaba la ruta de licencia_expirada como vista dedicada
    path('licencia-expirada/', views.licencia_expirada, name='licencia_expirada'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = 'gestion.views.error_404'
