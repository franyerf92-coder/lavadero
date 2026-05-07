from django.db import models
from django.contrib.auth.models import User
import urllib.parse
from django.utils import timezone


# ==========================================================
# 1. OPCIONES Y ENUMERACIONES (CHOICES)
# ==========================================================

class Cargo(models.TextChoices):
    LAVADOR       = 'lavador',       'Lavador'
    CAJERO        = 'cajero',        'Cajero'
    ADMINISTRADOR = 'administrador', 'Administrador'
    SUPERVISOR    = 'supervisor',    'Supervisor'

class TipoContrato(models.TextChoices):
    INDEFINIDO    = 'indefinido',   'Término Indefinido'
    FIJO          = 'fijo',         'Término Fijo'
    OBRA_LABOR    = 'obra_labor',   'Obra o Labor'
    PRESTACION    = 'prestacion',   'Prestación de Servicios'

class EstadoLaboral(models.TextChoices):
    ACTIVO        = 'activo',       'Activo'
    VACACIONES    = 'vacaciones',   'En Vacaciones'
    INCAPACIDAD   = 'incapacidad',  'Incapacidad'
    RETIRADO      = 'retirado',     'Retirado'

# ==========================================================
# 2. FUNCIONES DE RUTA PARA ARCHIVOS
# ==========================================================

def ruta_foto_empleado(instance, filename):
    ext = filename.split('.')[-1]
    return f'empleados/fotos/{instance.numero_documento}.{ext}'

def ruta_documento(instance, filename):
    return f'empleados/documentos/{instance.empleado.numero_documento}/{filename}'

# ==========================================================
# 3. MODELOS DE INVENTARIO Y SERVICIOS
# ==========================================================

class Articulo(models.Model):
    nombre = models.CharField(max_length=100)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    stock_actual = models.IntegerField(default=0, help_text="Cantidad disponible actualmente")
    stock_minimo = models.IntegerField(default=5, help_text="Avisar cuando quede menos de esta cantidad")

    def __str__(self):
        return f"{self.nombre} (Quedan: {self.stock_actual})"

class ServicioLavado(models.Model):
    TIPOS = [
        ('normal', 'Lavado Normal'),
        ('encerado', 'Lavado y Encerado'),
        ('motor', 'Lavado de Motor'),
        ('completo', 'Motor, Encerado, Cojinería'),
    ]
    nombre = models.CharField(max_length=50, choices=TIPOS)
    precio = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.get_nombre_display()

# ==========================================================
# 4. GESTIÓN DE PERSONAL
# ==========================================================

class Empleado(models.Model):
    usuario = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='empleado', verbose_name='Usuario del sistema'
    )
    primer_nombre = models.CharField('Primer nombre', max_length=60)
    segundo_nombre = models.CharField('Segundo nombre', max_length=60, blank=True)
    primer_apellido = models.CharField('Primer apellido', max_length=60)
    segundo_apellido = models.CharField('Segundo apellido', max_length=60, blank=True)
    numero_documento = models.CharField('Número de documento', max_length=20, unique=True)
    fecha_nacimiento = models.DateField('Fecha de nacimiento')
    telefono = models.CharField('Teléfono / WhatsApp', max_length=20)
    email = models.EmailField('Correo electrónico', blank=True)
    direccion = models.CharField('Dirección de residencia', max_length=200, blank=True)
    ciudad = models.CharField('Ciudad', max_length=80, default='Cúcuta')
    foto = models.ImageField('Foto', upload_to=ruta_foto_empleado, null=True, blank=True)
    
    cargo = models.CharField('Cargo', max_length=20, choices=Cargo.choices, default=Cargo.LAVADOR)
    tipo_contrato = models.CharField('Contrato', max_length=20, choices=TipoContrato.choices, default=TipoContrato.PRESTACION)
    estado = models.CharField('Estado', max_length=15, choices=EstadoLaboral.choices, default=EstadoLaboral.ACTIVO)
    
    fecha_ingreso = models.DateField('Fecha de ingreso')
    fecha_retiro = models.DateField('Fecha de retiro', null=True, blank=True)
    salario_base = models.DecimalField('Salario base', max_digits=10, decimal_places=0, default=0)
    porcentaje_comision = models.DecimalField('% Comisión', max_digits=5, decimal_places=2, default=0)
    
    contacto_emergencia_nombre = models.CharField('Contacto Emergencia', max_length=100, blank=True)
    contacto_emergencia_telefono = models.CharField('Tel. Emergencia', max_length=20, blank=True)
    notas = models.TextField('Notas internas', blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Empleado'
        verbose_name_plural = 'Empleados'
        ordering = ['primer_apellido', 'primer_nombre']

    def __str__(self):
        return f'{self.nombre_completo} — {self.get_cargo_display()}'

    @property
    def nombre_completo(self):
        partes = [self.primer_nombre, self.segundo_nombre, self.primer_apellido, self.segundo_apellido]
        return ' '.join(p for p in partes if p).title()

    def servicios_completados_hoy(self):
        hoy = timezone.now().date()
        if self.usuario:
            return Orden.objects.filter(operario=self.usuario, completado=True, fecha_creacion__date=hoy).count()
        return 0

class DocumentoEmpleado(models.Model):
    TIPO_CHOICES = [
        ('hoja_vida', 'Hoja de Vida'),
        ('cedula', 'Cédula'),
        ('contrato', 'Contrato'),
        ('otro', 'Otro'),
    ]
    empleado = models.ForeignKey(Empleado, on_delete=models.CASCADE, related_name='documentos')
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES, default='otro')
    nombre = models.CharField(max_length=120)
    archivo = models.FileField(upload_to=ruta_documento)
    fecha_subida = models.DateTimeField(auto_now_add=True)

# ==========================================================
# 5. MODELO DE ÓRDENES (GESTIÓN PRINCIPAL)
# ==========================================================

class Orden(models.Model):
    placa = models.CharField(max_length=10)
    nombre_cliente = models.CharField(max_length=100, null=True, blank=True, verbose_name="Nombre del Cliente")
    fecha_cita = models.DateTimeField(null=True, blank=True, verbose_name="Fecha y Hora de la Cita")
    servicio = models.ForeignKey(ServicioLavado, on_delete=models.CASCADE)
    articulos_extra = models.ManyToManyField(Articulo, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    pagado = models.BooleanField(default=False)
    
    METODOS_PAGO = [
        ('efectivo', 'Efectivo'),
        ('nequi', 'Nequi'),
        ('daviplata', 'Daviplata'),
        ('bancolombia', 'Bancolombia'),
        ('tarjeta', 'Tarjeta'),
    ]
    metodo_pago = models.CharField(max_length=20, choices=METODOS_PAGO, default='efectivo', verbose_name="Método de Pago")
    telefono_cliente = models.CharField(max_length=15, null=True, blank=True, verbose_name="Teléfono")
    # FIX: campo celular_cliente faltaba en el modelo pero se usaba en views.py (enviar_recibo_whatsapp)
    celular_cliente = models.CharField(max_length=15, null=True, blank=True, verbose_name="Celular WhatsApp")
    observaciones = models.TextField(null=True, blank=True, help_text="Reporte de daños o notas")
    completado = models.BooleanField(default=False)
    operario = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        limit_choices_to={'groups__name': 'Lavadores'},
        verbose_name="Lavador asignado"
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        nombre = self.nombre_cliente if self.nombre_cliente else "Sin nombre"
        return f"{self.placa.upper()} - {nombre}"

    def save(self, *args, **kwargs):
        if self.telefono_cliente:
            self.telefono_cliente = "".join(filter(str.isdigit, self.telefono_cliente))
        
        # FIX: había dos métodos save() duplicados, se unificó en uno solo
        is_new = self.pk is None
        super().save(*args, **kwargs)
        
        precio_lavado = self.servicio.precio
        precio_extras = 0
        if not is_new:
            precio_extras = sum(a.precio for a in self.articulos_extra.all())
        
        nuevo_total = precio_lavado + precio_extras
        
        if self.total != nuevo_total:
            Orden.objects.filter(pk=self.pk).update(total=nuevo_total)
            
        if self.completado:
            self.descontar_inventario()

    def generar_mensaje_whatsapp(self):
        cliente = self.nombre_cliente if self.nombre_cliente else "Cliente"
        nombre_servicio = self.servicio.get_nombre_display()
        lavador = self.operario.username.upper() if self.operario else "PERSONAL DE TURNO"

        texto = (
            f"✨ *AQUATUS PRIME - Recibo Digital* ✨\n\n"
            f"👤 *Cliente:* {cliente}\n"
            f"🚗 *Placa:* {self.placa.upper()}\n"
            f"🛠 *Servicio:* {nombre_servicio}\n"
            f"👤 *Lavador:* {lavador}\n"
            f"💰 *TOTAL:* ${self.total}\n\n"
            f"✅ Tu vehículo está listo. ¡Gracias por preferirnos!"
        )
        return urllib.parse.quote(texto)

    def descontar_inventario(self):
        for articulo in self.articulos_extra.all():
            if articulo.stock_actual > 0:
                from django.db.models import F
                Articulo.objects.filter(pk=articulo.pk).update(stock_actual=F('stock_actual') - 1)


# ==========================================================
# 6. FINANZAS Y CALIFICACIONES
# ==========================================================

class Gasto(models.Model):
    CATEGORIAS = [
        ('Insumos', 'Insumos'),
        ('Servicios', 'Servicios'),
        ('Mantenimiento', 'Mantenimiento'),
        ('Nomina', 'Nómina'),
        ('Otros', 'Otros'),
    ]
    descripcion = models.CharField(max_length=200)
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    fecha = models.DateTimeField(auto_now_add=True)
    categoria = models.CharField(max_length=50, choices=CATEGORIAS)

    def __str__(self):
        return f"{self.descripcion} - ${self.monto}"

class RegistroNomina(models.Model):
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name='nominas')
    periodo_inicio = models.DateField()
    periodo_fin = models.DateField()
    salario_base = models.DecimalField(max_digits=10, decimal_places=0, default=0)
    comision_calculada = models.DecimalField(max_digits=10, decimal_places=0, default=0)
    total_a_pagar = models.DecimalField(max_digits=10, decimal_places=0, default=0)
    estado = models.CharField(max_length=10, choices=[('pendiente', 'Pendiente'), ('pagado', 'Pagado')], default='pendiente')

    def save(self, *args, **kwargs):
        self.total_a_pagar = self.salario_base + self.comision_calculada
        super().save(*args, **kwargs)

class Calificacion(models.Model):
    empleado = models.ForeignKey(User, on_delete=models.CASCADE, related_name='calificaciones')
    puntuacion = models.IntegerField(default=5)
    comentario = models.TextField(blank=True, null=True)
    fecha = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.puntuacion} estrellas para {self.empleado.username}"
    
class LicenciaSoftware(models.Model):
    empresa = models.CharField(max_length=100, default="Aquatus Prime")
    fecha_vencimiento = models.DateTimeField()
    activa = models.BooleanField(default=True)

    def esta_vigente(self):
        return self.activa and self.fecha_vencimiento > timezone.now()

    def __str__(self):
        return f"Licencia {self.empresa}"
