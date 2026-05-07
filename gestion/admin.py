from django.contrib import admin
from django.utils.html import format_html
from .models import Articulo, ServicioLavado, Orden
from django.contrib import admin
from django.utils.html import format_html
from .models import LicenciaSoftware
from .models import (
    Articulo, ServicioLavado, Orden, Gasto, 
    Empleado, DocumentoEmpleado, RegistroNomina
)

admin.site.site_header = "Panel Administrativo Aquatus Prime"

# ==========================================================
# CONFIGURACIÓN DE ÓRDENES (CORREGIDO)
# ==========================================================
@admin.register(Orden)
class OrdenAdmin(admin.ModelAdmin):
    # He quitado 'total' porque no existe en tu modelo Orden
    list_display = ('placa', 'servicio', 'operario', 'fecha_creacion', 'completado', 'pagado')
    list_filter = ('pagado', 'completado', 'operario', 'fecha_creacion', 'servicio')
    ordering = ('-fecha_creacion',)
    
    search_fields = ('placa',)
    # Asegúrate de cerrar el paréntesis aquí abajo:
    list_editable = ('pagado', 'completado')
# ==========================================================
# CONFIGURACIÓN DE ARTÍCULOS
# ==========================================================

@admin.register(Articulo)
class ArticuloAdmin(admin.ModelAdmin):
    # 2. En list_display ponemos los nombres de las funciones que creamos abajo
    list_display = ('nombre', 'precio_formateado', 'stock_actual', 'alerta_inventario')
    list_editable = ('stock_actual',) 
    
    def precio_formateado(self, obj):
        try:
            # Convertimos a entero para poder usar el formato de miles {:,}
            valor = int(obj.precio)
            return format_html('<strong>${:,}</strong>', valor)
        except (ValueError, TypeError):
            # Si hay un error (por ejemplo, si el precio está vacío), muestra el valor tal cual
            return format_html('<strong>${}</strong>', obj.precio)
    
    precio_formateado.short_description = "Precio"

    def alerta_inventario(self, obj):
        # Es mejor usar una variable para el stock
        stock = obj.stock_actual
        
        if stock <= 5:
            # Pasamos el texto "⚠️ RECOMPRAR" como un argumento separado
            return format_html('<span style="color: #d32f2f; font-weight: bold;">{}</span>', "⚠️ RECOMPRAR")
        
        return format_html('<span style="color: #2e7d32;">{}</span>', "✅ Stock OK")
    alerta_inventario.short_description = "Estado de Inventario"

# 5. Registrar el resto de modelos
admin.site.register(ServicioLavado)

# --- Configuración de Documentos (se verán dentro del Empleado) ---
class DocumentoInline(admin.TabularInline):
    model = DocumentoEmpleado
    extra = 1  # Permite subir un archivo nuevo de inmediato
    fields = ('tipo', 'nombre', 'archivo')

# --- Configuración del Modelo Empleado ---
@admin.register(Empleado)
class EmpleadoAdmin(admin.ModelAdmin):
    # Qué columnas se ven en la lista principal
    list_display = ('mostrar_foto', 'primer_apellido', 'primer_nombre', 'cargo', 'estado', 'telefono')
    
    # Filtros laterales
    list_filter = ('cargo', 'estado', 'ciudad')
    
    # Buscador por nombre o documento
    search_fields = ('primer_nombre', 'primer_apellido', 'numero_documento')
    
    # Organiza el formulario de edición por secciones
    fieldsets = (
        ('Información Personal', {
            'fields': (('primer_nombre', 'segundo_nombre'), ('primer_apellido', 'segundo_apellido'), 
                       'numero_documento', 'fecha_nacimiento', 'foto')
        }),
        ('Contacto', {
            'fields': (('telefono', 'email'), 'direccion', 'ciudad')
        }),
        ('Datos Laborales', {
            'fields': ('usuario', ('cargo', 'tipo_contrato', 'estado'), 
                       ('fecha_ingreso', 'fecha_retiro'), ('salario_base', 'porcentaje_comision'))
        }),
        ('Emergencias y Notas', {
            'fields': (('contacto_emergencia_nombre', 'contacto_emergencia_telefono'), 'notas'),
            'classes': ('collapse',) # Esta sección se puede ocultar/mostrar
        }),
    )

    # Permite gestionar documentos (HV, Cédula) dentro del mismo empleado
    inlines = [DocumentoInline]

    # Función para mostrar la miniatura de la foto en la lista
    def mostrar_foto(self, obj):
        if obj.foto:
            return format_html('<img src="{}" style="width: 45px; height: 45px; border-radius: 50%; object-fit: cover;" />', obj.foto.url)
        return format_html('<span style="color: #999;">Sin foto</span>')
    
    mostrar_foto.short_description = 'Imagen'

# --- Otros Modelos ---
@admin.register(RegistroNomina)
class NominaAdmin(admin.ModelAdmin):
    list_display = ('empleado', 'periodo_inicio', 'periodo_fin', 'total_a_pagar', 'estado')
    list_filter = ('estado', 'periodo_fin')


@admin.register(LicenciaSoftware)
class LicenciaAdmin(admin.ModelAdmin):
    list_display = ('empresa', 'fecha_vencimiento', 'activa')

    # Solo tu usuario exacto puede ver el módulo
    def has_module_permission(self, request):
        return request.user.username == 'EMMANUELPEREZ18'

    # Solo tu usuario puede ver la lista y editar
    def has_view_permission(self, request, obj=None):
        return request.user.username == 'EMMANUELPEREZ18'
    
    def has_change_permission(self, request, obj=None):
        return request.user.username == 'EMMANUELPEREZ18'