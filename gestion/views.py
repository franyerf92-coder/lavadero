from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from .models import Orden, ServicioLavado, Gasto, Articulo, Calificacion
from django.db.models import Sum, Count, Q
from django.utils import timezone
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.contrib import messages
from datetime import datetime, date
import json
import os
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from django.conf import settings
import pandas as pd
from io import BytesIO  # FIX: faltaba este import (usado en exportar_personal_excel)
from django.utils.timezone import make_aware
from .models import Orden, Gasto
from .models import Empleado, RegistroNomina
import urllib.parse
from datetime import timedelta
import mercadopago
from .models import LicenciaSoftware
from django.views.decorators.csrf import csrf_exempt
from openpyxl.chart import BarChart, Reference
from django.http import JsonResponse
from .models import Cargo


PLANES_AQUATUS = {
    '1': {'nombre': 'Mensual', 'precio': 50000, 'dias': 30},
    '6': {'nombre': 'Semestral', 'precio': 250000, 'dias': 180},
    '12': {'nombre': 'Anual', 'precio': 450000, 'dias': 365},
}

# ==========================================================
# MÓDULO DE PAGOS - MERCADO PAGO (AQUATUS PRIME)
# ==========================================================

def iniciar_pago_licencia(request, plan_id):
    sdk = mercadopago.SDK("APP_USR-2310346951430505-042315-fcf18e071bd1382a76b7f615aac35c61-3356347772")
    
    plan = PLANES_AQUATUS.get(str(plan_id))
    if not plan:
        return redirect('licencia_expirada')

    dominio_seguro = "https://perezsandoval.tail90367b.ts.net"

    preference_data = {
        "items": [{
            "title": f"Licencia Aquatus Prime - {plan['nombre']}",
            "quantity": 1,
            "unit_price": plan['precio'],
            "currency_id": "COP",
        }],
        "back_urls": {
            "success": f"{dominio_seguro}/pago-exitoso/",
            "failure": f"{dominio_seguro}/licencia-expirada/",
            "pending": f"{dominio_seguro}/pago-exitoso/",
        },
        "auto_return": "approved",
        "external_reference": str(plan_id),
        "notification_url": f"{dominio_seguro}/pagos/webhook/"
    }

    preference_response = sdk.preference().create(preference_data)
    preference = preference_response.get("response")

    if preference and "init_point" in preference:
        return redirect(preference["init_point"])
    else:
        print("ERROR AL CREAR PREFERENCIA:", preference_response)
        return HttpResponse(f"Error de Mercado Pago: {preference.get('message', 'No se pudo generar el link')}")

@csrf_exempt
def mercado_pago_webhook(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            sdk = mercadopago.SDK("APP_USR-2310346951430505-042315-fcf18e071bd1382a76b7f615aac35c61-3356347772")

            if data.get("type") == "payment":
                payment_id = data.get("data", {}).get("id")
                payment_info = sdk.payment().get(payment_id)
                payment_data = payment_info["response"]

                if payment_data.get("status") == "approved":
                    plan_id = payment_data.get("external_reference")
                    licencia = LicenciaSoftware.objects.first()
                    
                    if licencia:
                        dias = {'1': 30, '6': 180, '12': 365}.get(plan_id, 0)
                        fecha_base = licencia.fecha_vencimiento if licencia.esta_vigente() else timezone.now()
                        licencia.fecha_vencimiento = fecha_base + timedelta(days=dias)
                        licencia.save()
            
            return HttpResponse(status=200)
        except Exception as e:
            print(f"Error en Webhook: {e}")
            return HttpResponse(status=500)
            
    return HttpResponse(status=400)

def pago_exitoso(request):
    return render(request, 'gestion/pago_exitoso.html')

# ==========================================================
# 1. PERMISOS Y REDIRECCIÓN
# ==========================================================

def es_cajero(user):
    return user.groups.filter(name='Cajeros').exists() or user.is_superuser

def es_lavador(user):
    return user.groups.filter(name='Lavadores').exists() or user.is_superuser

@login_required
def login_success(request):
    """Redirección según el rol del empleado."""
    if request.user.is_superuser:
        return redirect('home')
    if request.user.groups.filter(name='Lavadores').exists():
        return redirect('panel_lavador')
    if request.user.groups.filter(name='Cajeros').exists():
        return redirect('caja')
    return redirect('home')

# ==========================================================
# 2. PANEL DE ADMINISTRACIÓN (HOME)
# ==========================================================

@login_required
def home(request):
    """Panel principal para el Administrador."""
    if request.method == 'POST' and 'crear_orden' in request.POST:
        placa = request.POST.get('placa')
        servicio_id = request.POST.get('servicio')
        
        if placa and servicio_id:
            servicio_obj = get_object_or_404(ServicioLavado, id=servicio_id)
            lavador_id = request.POST.get('lavador_asignado')
            lavador_obj = User.objects.filter(id=lavador_id).first() if lavador_id else None

            nueva_orden = Orden.objects.create(
                placa=placa.upper(),
                nombre_cliente=request.POST.get('nombre_cliente'),
                servicio=servicio_obj,
                operario=lavador_obj,
                telefono_cliente=request.POST.get('telefono'),
                observaciones=request.POST.get('observaciones', ''),
            )
            
            articulo_id = request.POST.get('articulos')
            if articulo_id:
                nueva_orden.articulos_extra.set([articulo_id])
            
            messages.success(request, f"Orden {placa} creada con éxito.")
            return redirect('home')

    servicios = ServicioLavado.objects.all()
    articulos = Articulo.objects.all()
    lavadores = User.objects.filter(groups__name='Lavadores')
    
    return render(request, 'gestion/home.html', {
        'servicios': servicios,
        'articulos': articulos,
        'lavadores': lavadores
    })

# ==========================================================
# 3. ZONA DE PATIO (LAVADORES)
# ==========================================================

@login_required
@user_passes_test(es_lavador)
def panel_lavador(request):
    hoy = timezone.now().date()
    mis_lavados_hoy = Orden.objects.filter(completado=True, operario=request.user, fecha_creacion__date=hoy)
    ordenes_pendientes = Orden.objects.filter(completado=False).order_by('id')

    return render(request, 'gestion/lavador.html', {
        'ordenes': ordenes_pendientes,
        'ordenes_listas_hoy': mis_lavados_hoy.count(),
        'mis_lavados_hoy': mis_lavados_hoy
    })

@login_required
def marcar_listo(request, orden_id):
    if request.user.is_superuser:
        messages.warning(request, "Modo lectura para administrador.")
        return redirect('panel_lavador')

    orden = get_object_or_404(Orden, id=orden_id)
    orden.completado = True
    if not orden.operario:
        orden.operario = request.user
    orden.save()
    return redirect('panel_lavador')

# ==========================================================
# 4. PANEL DE CAJA Y COBROS
# ==========================================================

@login_required
@user_passes_test(es_cajero)
def panel_caja(request):
    hoy = timezone.now().date()
    if request.method == 'POST' and 'registrar_gasto' in request.POST:
        if not request.user.is_superuser:
            Gasto.objects.create(
                descripcion=request.POST.get('descripcion'),
                monto=request.POST.get('monto'),
                categoria=request.POST.get('categoria', 'Otros')
            )
            return redirect('caja')

    ordenes_por_cobrar = Orden.objects.filter(pagado=False).order_by('-id')
    ventas_hoy = Orden.objects.filter(pagado=True, fecha_creacion__date=hoy).aggregate(Sum('total'))['total__sum'] or 0
    gastos_hoy = Gasto.objects.filter(fecha__date=hoy).aggregate(Sum('monto'))['monto__sum'] or 0

    return render(request, 'gestion/caja.html', {
        'ordenes': ordenes_por_cobrar,
        'total_pendiente': ordenes_por_cobrar.aggregate(Sum('total'))['total__sum'] or 0,
        'ventas': ventas_hoy,
        'gastos': gastos_hoy,
        'saldo': ventas_hoy - gastos_hoy
    })

# FIX: cobrar_orden necesitaba @login_required
@login_required
def cobrar_orden(request, orden_id):
    if request.method == 'POST':
        orden = get_object_or_404(Orden, id=orden_id)
        metodo = request.POST.get('metodo_pago')
        orden.pagado = True
        orden.metodo_pago = metodo
        orden.save()
        messages.success(request, f"¡Orden de la placa {orden.placa} cobrada!")
    return redirect('caja')

@login_required
def imprimir_ticket(request, orden_id):
    orden = get_object_or_404(Orden, id=orden_id)
    return render(request, 'gestion/ticket.html', {'orden': orden})

# ==========================================================
# 5. REPORTES Y EXPORTACIÓN
# ==========================================================

@login_required
def descargar_reporte_excel(request):
    fecha_str = request.GET.get('fecha')
    
    try:
        fecha_consulta = datetime.strptime(fecha_str, '%Y-%m-%d').date() if fecha_str else timezone.now().date()
    except (ValueError, TypeError):
        fecha_consulta = timezone.now().date()
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Reporte Aquatus"
    
    headers = ['HORA', 'PLACA', 'CLIENTE', 'SERVICIO', 'VALOR']
    ws.append(headers)
    
    ordenes = Orden.objects.filter(pagado=True, fecha_creacion__date=fecha_consulta)
    
    for o in ordenes:
        ws.append([
            o.fecha_creacion.strftime('%H:%M'), 
            o.placa, 
            o.nombre_cliente or '', 
            str(o.servicio), 
            float(o.total)  # FIX: convertir Decimal a float para Excel
        ])
    
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename=Reporte_{fecha_consulta}.xlsx'
    
    wb.save(response)
    return response

# ==========================================================
# 6. OTROS MÓDULOS
# ==========================================================

def pedido_cliente(request):
    if request.method == 'POST':
        placa = request.POST.get('placa')
        if placa:
            servicio_obj = get_object_or_404(ServicioLavado, id=request.POST.get('servicio'))
            Orden.objects.create(
                placa=placa.upper(),
                nombre_cliente=request.POST.get('nombre_cliente'),
                servicio=servicio_obj,
                total=servicio_obj.precio,
                telefono_cliente=request.POST.get('telefono'),
                pagado=False,
                completado=False
            )
            return redirect('confirmacion')
    
    return render(request, 'gestion/pedido_cliente.html', {
        'servicios': ServicioLavado.objects.all(),
        'articulos': Articulo.objects.all(),
        'lavadores': User.objects.filter(groups__name='Lavadores')
    })

def confirmacion(request):
    return render(request, 'gestion/confirmacion.html')

def calificar_atencion(request):
    if request.method == 'POST':
        empleado_obj = get_object_or_404(User, id=request.POST.get('empleado'))
        Calificacion.objects.create(
            empleado=empleado_obj,
            puntuacion=request.POST.get('estrellas'),
            comentario=request.POST.get('comentario')
        )
        return redirect('confirmacion')
    return render(request, 'gestion/calificar.html', {'empleados': User.objects.filter(groups__name__in=['Lavadores', 'Cajeros'])})

@login_required
def ver_calificaciones(request):
    resenas = Calificacion.objects.all().order_by('-fecha')
    return render(request, 'gestion/admin_resenas.html', {'resenas': resenas})

@login_required
def gestionar_articulos(request):
    if request.method == 'POST':
        Articulo.objects.create(
            nombre=request.POST.get('nombre'),
            stock_actual=request.POST.get('stock'),
            precio=request.POST.get('precio')
        )
    return redirect('home')

def reportar_dano(request, orden_id):
    orden = get_object_or_404(Orden, id=orden_id)
    if request.method == 'POST':
        orden.observaciones = request.POST.get('observaciones')
        orden.save()
        return redirect('panel_lavador')
    return render(request, 'gestion/reportar_dano.html', {'orden': orden})

@login_required
def marcar_pagado(request, orden_id):
    orden = get_object_or_404(Orden, id=orden_id)
    orden.pagado = True
    orden.save()
    return redirect('caja')

def enviar_recibo_whatsapp(request, orden_id):
    orden = get_object_or_404(Orden, id=orden_id)
    
    # FIX: usar celular_cliente si está disponible, si no telefono_cliente
    numero_raw = str(orden.celular_cliente or orden.telefono_cliente or '').replace(" ", "").replace("-", "").replace("+", "")
    if not numero_raw:
        messages.warning(request, "Esta orden no tiene número de celular registrado.")
        return redirect('caja')
    numero = f"57{numero_raw}" if not numero_raw.startswith('57') else numero_raw

    texto = (
        f"✨ *AQUATUS PRIME - Recibo Digital* ✨\n\n"
        f"👤 *Cliente:* {orden.nombre_cliente or 'Cliente'}\n"
        f"🚗 *Placa:* {orden.placa.upper()}\n"
        f"🛠 *Servicio:* {orden.servicio.nombre}\n"
        f"👤 *Lavador:* {orden.operario.get_full_name() if orden.operario else 'Asignado'}\n"
        f"💰 *TOTAL:* ${orden.total}\n\n"
        f"✅ Tu vehículo está listo. ¡Gracias por preferirnos!"
    )
    mensaje_codificado = urllib.parse.quote(texto)
    url_final = f"https://wa.me/{numero}?text={mensaje_codificado}"
    return redirect(url_final)

@login_required
@user_passes_test(lambda u: u.is_superuser)
def reporte_diario(request):
    """Reporte con filtro de fechas para consulta histórica y gráficas."""
    fecha_inicio_str = request.GET.get('fecha_inicio')
    fecha_fin_str = request.GET.get('fecha_fin')
    
    ordenes = Orden.objects.filter(pagado=True)
    gastos = Gasto.objects.all()

    if fecha_inicio_str and fecha_fin_str:
        ordenes = ordenes.filter(fecha_creacion__date__range=[fecha_inicio_str, fecha_fin_str])
        gastos = gastos.filter(fecha__date__range=[fecha_inicio_str, fecha_fin_str])
    else:
        hoy = timezone.now().date()
        ordenes = ordenes.filter(fecha_creacion__date=hoy)
        gastos = gastos.filter(fecha__date=hoy)
    
    total_ventas = ordenes.aggregate(Sum('total'))['total__sum'] or 0
    total_gastos = gastos.aggregate(Sum('monto'))['monto__sum'] or 0
    productividad = ordenes.values('operario__username').annotate(total=Count('id'))

    context = {
        'hoy': timezone.now().date(),
        'ventas_lista': ordenes.order_by('-fecha_creacion'),
        'total_ventas': total_ventas,
        'total_gastos': total_gastos,
        'balance': total_ventas - total_gastos,
        'labels_prod': json.dumps([p['operario__username'] for p in productividad if p['operario__username']]),
        'data_prod': json.dumps([p['total'] for p in productividad]),
        'fecha_inicio': fecha_inicio_str,
        'fecha_fin': fecha_fin_str,
    }
    return render(request, 'gestion/reporte_diario.html', context)

@login_required
def lista_empleados(request):
    q = request.GET.get('q', '')
    cargo_sel = request.GET.get('cargo', '')
    
    empleados = Empleado.objects.all()

    if q:
        empleados = empleados.filter(
            primer_nombre__icontains=q
        ) | empleados.filter(
            numero_documento__icontains=q
        ) | empleados.filter(
            telefono__icontains=q
        )

    if cargo_sel:
        empleados = empleados.filter(cargo=cargo_sel)

    stats = {
        'total': Empleado.objects.count(),
        'activos': Empleado.objects.filter(estado='activo').count(),
        'retirados': Empleado.objects.filter(estado='retirado').count(),
        'con_usuario': Empleado.objects.exclude(usuario=None).count(),
    }

    # FIX: Cargo.choices existe porque Cargo es TextChoices
    cargos = Cargo.choices

    return render(request, 'gestion/lista_empleados.html', {
        'empleados': empleados,
        'stats': stats,
        'cargos': cargos,
        'q': q,
        'cargo_sel': cargo_sel
    })

@login_required
def perfil_empleado(request, empleado_id):
    """Muestra el detalle, foto y documentos de un empleado específico."""
    empleado = get_object_or_404(Empleado, id=empleado_id)
    documentos = empleado.documentos.all()
    return render(request, 'gestion/perfil_empleado.html', {
        'empleado': empleado,
        'documentos': documentos
    })

@login_required
@user_passes_test(lambda u: u.is_superuser)
def generar_nomina(request):
    """Lógica para calcular el pago del periodo."""
    messages.success(request, "Módulo de nómina preparado para cálculo.")
    return redirect('lista_empleados')

def exportar_personal_excel(request):
    """Genera un Excel de empleados."""
    empleados = Empleado.objects.all()
    data = [{
        'Nombre': e.nombre_completo,
        'Documento': e.numero_documento,
        'Cargo': e.get_cargo_display(),
        'Estado': e.get_estado_display()
    } for e in empleados]

    df = pd.DataFrame(data)
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=Personal_Aquatus.xlsx'
    
    with pd.ExcelWriter(response, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    return response

def exportar_excel_contador(request):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Reporte Aquatus Prime"

    header_fill = PatternFill(start_color="C5E0B4", end_color="C5E0B4", fill_type="solid")
    column_fill = PatternFill(start_color="000033", end_color="000033", fill_type="solid")
    data_fill = PatternFill(start_color="9BC2E6", end_color="9BC2E6", fill_type="solid")
    
    white_font = Font(color="FFFFFF", bold=True)
    black_font_bold = Font(bold=True)
    border_thin = Border(left=Side(style='thin'), right=Side(style='thin'), 
                         top=Side(style='thin'), bottom=Side(style='thin'))
    center_align = Alignment(horizontal="center", vertical="center")

    ws.merge_cells('B2:F4')
    top_cell = ws['B2']
    top_cell.value = "AQUATUS PRIME\nNIT: 123.456.789-0\nReporte del: " + datetime.now().strftime('%Y-%m-%d')
    top_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    top_cell.font = black_font_bold
    top_cell.fill = header_fill

    headers = ['FECHA', 'PLACAS', 'CLIENTE', 'SERVICIO', 'MÉTODO PAGO', 'TOTAL']
    for col_num, header_title in enumerate(headers, 2):
        cell = ws.cell(row=5, column=col_num)
        cell.value = header_title
        cell.fill = column_fill
        cell.font = white_font
        cell.alignment = center_align
        cell.border = border_thin

    ordenes = Orden.objects.filter(pagado=True)
    row_num = 6
    total_general = 0

    for orden in ordenes:
        data = [
            orden.fecha_creacion.strftime('%d/%m/%Y'),
            orden.placa.upper(),
            orden.nombre_cliente or '',
            orden.servicio.nombre,
            # FIX: metodo_pago puede ser None en registros viejos
            (orden.metodo_pago or 'efectivo').capitalize(),
            float(orden.total)  # FIX: convertir Decimal a float
        ]
        
        for col_idx, value in enumerate(data, 2):
            cell = ws.cell(row=row_num, column=col_idx)
            cell.value = value
            cell.fill = data_fill
            cell.border = border_thin
            if col_idx == 7:
                cell.number_format = '"$"#,##0'
        
        total_general += float(orden.total)
        row_num += 1

    ws.merge_cells(f'B{row_num}:E{row_num}')
    footer_label = ws.cell(row=row_num, column=2)
    footer_label.value = "TOTAL INGRESOS:"
    footer_label.font = black_font_bold
    footer_label.alignment = Alignment(horizontal="right")
    footer_label.fill = data_fill
    footer_label.border = border_thin

    footer_val = ws.cell(row=row_num, column=6)
    footer_val.value = total_general
    footer_val.font = black_font_bold
    footer_val.fill = data_fill
    footer_val.border = border_thin
    footer_val.number_format = '"$"#,##0'

    column_widths = [15, 12, 20, 15, 15, 15]
    for i, width in enumerate(column_widths, 2):
        ws.column_dimensions[get_column_letter(i)].width = width

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename=Reporte_Aquatus_{datetime.now().strftime("%Y-%m-%d")}.xlsx'
    wb.save(response)
    return response

def crear_empleado(request):
    if request.method == 'POST':
        try:
            Empleado.objects.create(
                primer_nombre=request.POST.get('primer_nombre'),
                segundo_nombre=request.POST.get('segundo_nombre', ''),
                primer_apellido=request.POST.get('primer_apellido'),
                segundo_apellido=request.POST.get('segundo_apellido', ''),
                numero_documento=request.POST.get('numero_documento'),
                fecha_nacimiento=request.POST.get('fecha_nacimiento'),
                telefono=request.POST.get('telefono'),
                email=request.POST.get('email', ''),
                direccion=request.POST.get('direccion', ''),
                ciudad=request.POST.get('ciudad', 'Cúcuta'),
                cargo=request.POST.get('cargo'),
                tipo_contrato=request.POST.get('tipo_contrato', 'PRESTACION'),
                salario_base=request.POST.get('salario_base', 0),
                porcentaje_comision=request.POST.get('porcentaje_comision', 0),
                fecha_ingreso=request.POST.get('fecha_ingreso') or date.today(),
                contacto_emergencia_nombre=request.POST.get('contacto_emergencia_nombre', ''),
                contacto_emergencia_telefono=request.POST.get('contacto_emergencia_telefono', ''),
                notas=request.POST.get('notas', ''),
                foto=request.FILES.get('foto')
            )
            messages.success(request, "Empleado creado correctamente.")
            return redirect('lista_empleados')
        except Exception as e:
            messages.error(request, f"Error al guardar empleado: {e}")
            
    return render(request, 'gestion/crear_empleado.html')

@login_required
def dashboard(request):
    return render(request, 'gestion/dashboard.html')

def guardar_venta(request):
    if request.method == 'POST':
        placa = request.POST.get('placa', '').strip()
        total = request.POST.get('total', 0)
        metodo = request.POST.get('metodo_pago', 'efectivo')
        
        if not total:
            total = 0

        # FIX: normalizar método de pago a minúsculas para coincidir con choices del modelo
        metodo_lower = metodo.lower()
        metodo_map = {
            'efectivo': 'efectivo',
            'nequi': 'nequi',
            'daviplata': 'daviplata',
            'bancolombia': 'bancolombia',
            'bold': 'tarjeta',
            'tarjeta': 'tarjeta',
            'tarjeta bold': 'tarjeta',
        }
        metodo_final = metodo_map.get(metodo_lower, 'efectivo')

        if placa:
            orden = Orden.objects.filter(placa=placa.upper(), pagado=False).last()
            
            if orden:
                orden.pagado = True
                orden.metodo_pago = metodo_final
                orden.total = str(total).replace(',', '.')
                orden.save()
                messages.success(request, f"Venta de {placa} guardada.")
            else:
                messages.warning(request, f"No se encontró orden pendiente para la placa {placa}.")
        
        return redirect('caja')
    return JsonResponse({'status': 'error'}, status=400)

def licencia_expirada(request):
    from .models import LicenciaSoftware
    licencia = LicenciaSoftware.objects.first()
    fecha = licencia.fecha_vencimiento if licencia else None
    return render(request, 'gestion/licencia_expirada.html', {'fecha': fecha})

def error_404(request, exception):
    return render(request, 'gestion/404.html', status=404)

