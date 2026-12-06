import datetime
import hashlib
from decimal import Decimal
from django.db import models
from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


class PerfilGestor(models.Model):
    """Perfil exclusivo para Gestorías y Asesorías Colaboradoras de AutonoTax"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil_gestor')
    nombre_despacho = models.CharField(max_length=150)
    cif_nif = models.CharField(max_length=20, unique=True)
    numero_colegiado = models.CharField(max_length=50, blank=True, null=True)
    telefono = models.CharField(max_length=20)
    codigo_referido = models.CharField(max_length=30, unique=True, help_text="Código único para vincular clientes")

    # Control de Paquete y Cupos de Licencias
    plan_nombre = models.CharField(max_length=60, default="Paquete Starter (10 + 1 Gratis)")
    cuentas_pagadas = models.PositiveIntegerField(default=10, help_text="Licencias contratadas a 17€/mes")
    cuentas_gratis = models.PositiveIntegerField(default=1, help_text="Licencias incluidas sin coste en el paquete")
    fecha_alta = models.DateTimeField(auto_now_add=True)

    @property
    def cupo_total_cuentas(self):
        return self.cuentas_pagadas + self.cuentas_gratis

    @property
    def cuentas_disponibles(self):
        usadas = self.clientes_autonomos.count()
        return max(0, self.cupo_total_cuentas - usadas)

    def __str__(self):
        return f"{self.nombre_despacho} ({self.codigo_referido}) - Cupo: {self.cupo_total_cuentas}"


class GestorEmpleado(models.Model):
    """Asesor individual que trabaja dentro de una Gestoría afiliada"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='gestor_empleado')
    gestoria = models.ForeignKey(PerfilGestor, on_delete=models.CASCADE, related_name='equipo_gestores')
    nombre_completo = models.CharField(max_length=150)
    especialidad = models.CharField(max_length=100, default="Fiscal y Contable", blank=True)
    activo = models.BooleanField(default=True)
    fecha_alta = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nombre_completo} ({self.gestoria.nombre_despacho})"


class PerfilAutonomo(models.Model):
    """Información fiscal y mercantil obligatoria del autónomo emisor con candado de verificación"""
    REGIMENES = [
        ('EDV', 'Estimación Directa Simplificada'),
        ('EDN', 'Estimación Directa Normal'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    nif_nie = models.CharField(max_length=15, unique=True, verbose_name="NIF o NIE")
    nombre_fiscal = models.CharField(max_length=150)
    domicilio_fiscal = models.CharField(max_length=255, default='', help_text="Dirección obligatoria ante la AEAT")
    telefono = models.CharField(max_length=20, blank=True, null=True, help_text="Formato internacional, ej: +34600000000")
    actividad_profesional = models.CharField(max_length=100, help_text="Ej: Desarrollo Web, Asesoría Jurídica", blank=True, null=True)
    logo = models.ImageField(upload_to="logos_autonomos/", blank=True, null=True)
    regimen_fiscal = models.CharField(max_length=3, choices=REGIMENES, default='EDV')

    # CANDADOS DE SEGURIDAD EXIGIDOS PARA VERIFICACIÓN DE IDENTIDAD
    cuenta_verificada = models.BooleanField(default=False, help_text="Habilita o congela el acceso al Dashboard")
    codigo_verificacion_email = models.CharField(max_length=6, blank=True, null=True)
    codigo_verificacion_sms = models.CharField(max_length=6, blank=True, null=True)

    gestor_asignado = models.ForeignKey(
        PerfilGestor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='clientes_autonomos',
        help_text="Gestoría colaboradora que asesora a este autónomo"
    )

    gestor_empleado_asignado = models.ForeignKey(
        GestorEmpleado,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cartera_asignada',
        help_text="Asesor específico dentro de la gestoría que supervisa a este cliente"
    )

    def obtener_siguiente_numero_factura(self, tipo_serie='ORDINARIA') -> str:
        año_actual = datetime.date.today().year
        prefijo = f"F-{año_actual}-" if tipo_serie == 'ORDINARIA' else f"R-{año_actual}-"
        
        facturas_serie = FacturaEmitida.objects.filter(
            autonomo=self,
            numero_factura__startswith=prefijo
        )
        
        numero_mas_alto = 0
        for f in facturas_serie:
            try:
                numero_str = f.numero_factura.replace(prefijo, "")
                numero_int = int(numero_str)
                if numero_int > numero_mas_alto:
                    numero_mas_alto = numero_int
            except ValueError:
                pass
        
        siguiente_numero = numero_mas_alto + 1
        return f"{prefijo}{siguiente_numero:04d}"

    def __str__(self):
        return f"{self.nombre_fiscal} ({self.nif_nie})"
    

class NotaSupervision(models.Model):
    """Canal de comunicación y recomendaciones desde el Gestor hacia el Autónomo"""
    autonomo = models.ForeignKey(PerfilAutonomo, on_delete=models.CASCADE, related_name='notas_gestor')
    autor_nombre = models.CharField(max_length=150)
    rol_autor = models.CharField(max_length=50, default="Gestor Asignado")
    mensaje = models.TextField()
    leido_por_autonomo = models.BooleanField(default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Aviso para {self.autonomo.nombre_fiscal} - {self.fecha_creacion.strftime('%d/%m/%Y')}"


class Cliente(models.Model):
    """MÓDULO 1: Directorio y Base de Datos CRM de Clientes del Autónomo"""
    autonomo = models.ForeignKey(PerfilAutonomo, on_delete=models.CASCADE, related_name='clientes_crm')
    nombre_o_razon_social = models.CharField(max_length=150, verbose_name="Nombre o Razón Social")
    nif_nie = models.CharField(max_length=15, verbose_name="NIF / NIE")
    domicilio_fiscal = models.CharField(max_length=255, verbose_name="Domicilio Fiscal")
    telefono = models.CharField(max_length=20, help_text="Formato internacional, ej: +34600000000 para WhatsApp")
    email = models.EmailField(verbose_name="Correo Electrónico")
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('autonomo', 'nif_nie') # Evita duplicar el mismo cliente para un mismo autónomo

    def __str__(self):
        return f"{self.nombre_o_razon_social} ({self.nif_nie})"


class FacturaEmitida(models.Model):
    """Estructura de Facturación adaptada a VERI*FACTU vinculada al CRM"""
    TIPOS_SERIE = [
        ('ORDINARIA', 'Serie F (Ordinaria / Venta)'),
        ('RECTIFICATIVA', 'Serie R (Rectificativa / Modificación)'),
    ]
    TIPOS_IVA = [
        (Decimal('0.21'), '21% (General)'),
        (Decimal('0.10'), '10% (Reducido)'),
        (Decimal('0.04'), '4% (Superreducido)'),
        (Decimal('0.00'), '0% (Exento)'),
    ]

    autonomo = models.ForeignKey(PerfilAutonomo, on_delete=models.CASCADE, related_name='facturas_emitidas')
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name='facturas', null=True, help_text="Cliente desde la base de datos CRM")
    tipo_serie = models.CharField(max_length=15, choices=TIPOS_SERIE, default='ORDINARIA')
    numero_factura = models.CharField(max_length=50)
    fecha_emision = models.DateField(auto_now_add=True)
    fecha_operacion = models.DateField(default=datetime.date.today)
    
    # Mantenemos los campos de texto como copia estática histórica (Exigencia legal si el cliente cambia de dirección)
    cliente_nombre = models.CharField(max_length=150, blank=True)
    cliente_nif = models.CharField(max_length=15, blank=True)
    cliente_domicilio = models.CharField(max_length=255, blank=True)
    
    concepto = models.CharField(max_length=250, default="Servicios profesionales prestados")
    base_imponible = models.DecimalField(max_digits=12, decimal_places=2)
    porcentaje_iva = models.DecimalField(max_digits=4, decimal_places=2, choices=TIPOS_IVA, default=Decimal('0.21'))
    hash_verifactu = models.CharField(max_length=64, blank=True)

    class Meta:
        unique_together = ('autonomo', 'numero_factura')
        ordering = ['fecha_emision', 'numero_factura']

    @property
    def total_iva(self) -> Decimal:
        return (self.base_imponible * self.porcentaje_iva).quantize(Decimal('0.01'))

    @property
    def total_factura(self) -> Decimal:
        return (self.base_imponible + self.total_iva).quantize(Decimal('0.01'))

    def clean(self):
        super().clean()
        if self.fecha_operacion > datetime.date.today():
            raise ValidationError({"fecha_operacion": "La fecha de la operación no puede ser una fecha futura."})

        ultima_factura = FacturaEmitida.objects.filter(autonomo=self.autonomo, tipo_serie=self.tipo_serie).order_by('-id').first()
        if ultima_factura and self.fecha_emision and self.fecha_emision < ultima_factura.fecha_emision:
            raise ValidationError(f"Incumplimiento Cronológico AEAT.")

    def save(self, *args, **kwargs):
        # Al guardar, si se seleccionó un cliente del CRM, congelamos sus datos fiscales actuales en la factura
        if self.cliente:
            self.cliente_nombre = self.cliente.nombre_o_razon_social
            self.cliente_nif = self.cliente.nif_nie
            self.cliente_domicilio = self.cliente.domicilio_fiscal
            
        self.full_clean()
        if not self.hash_verifactu:
            ultima = FacturaEmitida.objects.filter(autonomo=self.autonomo).order_by('-id').first()
            hash_anterior = ultima.hash_verifactu if ultima else "INICIO_SERIE_VERIFACTU"
            cadena_datos = f"{self.numero_factura}|{self.fecha_emision}|{self.base_imponible}|{self.total_factura}|{hash_anterior}"
            self.hash_verifactu = hashlib.sha256(cadena_datos.encode('utf-8')).hexdigest()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.tipo_serie}] {self.numero_factura} - {self.cliente_nombre}"


class Cotizacion(models.Model):
    """Presupuestos vinculados de forma directa a la tabla unificada de Clientes"""
    ESTADOS = [
        ('BORRADOR', 'Borrador / En edición'),
        ('ENVIADO', 'Enviado al Cliente'),
        ('ACEPTADO', 'Aceptado (Listo para facturar)'),
        ('FACTURADO', 'Convertido en Factura'),
    ]

    autonomo = models.ForeignKey(PerfilAutonomo, on_delete=models.CASCADE, related_name='cotizaciones')
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name='cotizaciones', null=True)
    titulo_proyecto = models.CharField(max_length=250)
    mostrar_logo = models.BooleanField(default=True, help_text="Indica si se muestra el logo o el nombre fiscal en el PDF")

    
    # Copias estáticas para resguardo comercial rápido
    cliente_nombre = models.CharField(max_length=150, blank=True)
    cliente_nif = models.CharField(max_length=15, blank=True)
    cliente_telefono = models.CharField(max_length=20, blank=True)
    cliente_email = models.EmailField(blank=True)
    
    estado = models.CharField(max_length=10, choices=ESTADOS, default='BORRADOR')
    fecha_creacion = models.DateField(auto_now_add=True)

    @property
    def total_base_imponible(self) -> Decimal:
        total = sum(linea.coste_total for linea in self.lineas.all())
        return Decimal(total).quantize(Decimal('0.01'))

    def save(self, *args, **kwargs):
        if self.cliente:
            self.cliente_nombre = self.cliente.nombre_o_razon_social
            self.cliente_nif = self.cliente.nif_nie
            self.cliente_telefono = self.cliente.telefono
            self.cliente_email = self.cliente.email
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.titulo_proyecto} - {self.cliente_nombre}"


class LineaCotizacion(models.Model):
    cotizacion = models.ForeignKey(Cotizacion, on_delete=models.CASCADE, related_name='lineas')
    descripcion_elemento = models.CharField(max_length=250)
    width = models.PositiveIntegerField(default=1) # Cantidad
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def coste_total(self) -> Decimal:
        return (Decimal(self.width) * self.precio_unitario).quantize(Decimal('0.01'))


class GastoRecibido(models.Model):
    CATEGORIAS_HACIENDA = [
        ('ALM', 'Arrendamientos y cánones (Alquileres)'),
        ('CON', 'Conservación y reparación'),
        ('SPS', 'Servicios de profesionales independientes'),
        ('SUR', 'Suministros (Agua, Luz, Gas, Internet)'),
        ('TRA', 'Transportes y desplazamientos públicos'),
        ('PBL', 'Publicidad y relaciones públicas'),
        ('OEX', 'Otros gastos fiscalmente deducibles'),
    ]
    ESTADOS_PAGO = [('PENDIENTE', 'Por Pagar'), ('PAGADO', 'Pagada')]

    autonomo = models.ForeignKey(PerfilAutonomo, on_delete=models.CASCADE, related_name='gastos_recibidos')
    proveedor_nombre = models.CharField(max_length=150)
    proveedor_nif = models.CharField(max_length=15)
    numero_factura_recibida = models.CharField(max_length=50)
    fecha_gasto = models.DateField()
    categoria = models.CharField(max_length=3, choices=CATEGORIAS_HACIENDA, default='OEX')
    base_imponible = models.DecimalField(max_digits=12, decimal_places=2)
    porcentaje_iva = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('0.21'))
    estado_pago = models.CharField(max_length=10, choices=ESTADOS_PAGO, default='PENDIENTE')
    fecha_pago_real = models.DateField(null=True, blank=True)

# ==============================================================================
# MÓDULO DE ALTA DE AUTÓNOMOS (SISTEMA SEGURO Y COMPLIANT)
# ==============================================================================

class SolicitudAlta(models.Model):
    ESTADOS_TRAMITE = [
        ('BORRADOR', 'En progreso / Borrador'),
        ('PENDIENTE', 'Pendiente de revisión'),
        ('PROCESANDO', 'Enviado a la Administración'),
        ('COMPLETADO', 'Alta Confirmada'),
        ('RECHAZADO', 'Error / Rechazado'),
    ]

    MUTUAS_CHOICES = [
        ('001', 'Activa Mutua'),
        ('002', 'Asepeyo'),
        ('003', 'Fraternidad-Muprespa'),
        ('004', 'Fremap'),
        ('005', 'Gallega'),
        ('006', 'Ibermutua'),
        ('007', 'MAC'),
        ('008', 'MC Mutual'),
        ('009', 'Mutualia'),
        ('010', 'Mutua Universal'),
    ]

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='solicitud_alta')
    paso_actual = models.IntegerField(default=1)
    estado = models.CharField(max_length=20, choices=ESTADOS_TRAMITE, default='BORRADOR')
    
    # Paso 1: Datos Personales
    nif_nie = models.CharField(max_length=15, verbose_name="NIF o NIE", blank=True)
    nombre = models.CharField(max_length=100, blank=True)
    apellidos = models.CharField(max_length=100, blank=True)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    
    # Paso 2: Domicilio Fiscal
    direccion_fiscal = models.CharField(max_length=255, blank=True)
    codigo_postal = models.CharField(max_length=10, blank=True)
    localidad = models.CharField(max_length=100, blank=True)
    provincia = models.CharField(max_length=100, blank=True)
    
    # Paso 3: Actividad Económica Universal
    iae_codigo = models.CharField(max_length=20, verbose_name="Código de Sector", blank=True)
    cnae_codigo = models.CharField(max_length=10, verbose_name="Código CNAE", null=True, blank=True)
    descripcion_actividad = models.TextField(verbose_name="Descripción de la actividad", blank=True)
    fecha_inicio = models.DateField(null=True, blank=True, verbose_name="Fecha de inicio")
    
    # Paso 4: Seguridad Social
    mutua = models.CharField(max_length=5, choices=MUTUAS_CHOICES, null=True, blank=True)
    aplica_tarifa_plana = models.BooleanField(default=True, verbose_name="Aplica Tarifa Plana")
    
    # Paso 5: Datos de Cobro
    iban_cuenta = models.CharField(max_length=34, verbose_name="Cuenta Bancaria (IBAN)", blank=True)
    
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Solicitud Alta - {self.usuario.username} ({self.estado})"

# =========================================================================
# ADECUACION DE GASTOS Y DEDUCCIONES
# =========================================================================

class GastoRecibido(models.Model):
    """Almacena los gastos y tickets escaneados con cálculo inteligente de deducciones"""
    TIPOS_DOCUMENTO = [
        ('FACTURA', 'Factura Completa (Deduce IVA + IRPF)'),
        ('TICKET', 'Ticket / Factura Simplificada (Solo deduce IRPF)'),
    ]
    CATEGORIAS_GASTO = [
        ('GENERAL', 'Material, Software o Servicios (100% deducible)'),
        ('SUMINISTROS', 'Suministros Vivienda Habitual: Luz, Agua, Internet (30% de afectación)'),
        ('DIETAS', 'Manutención / Comidas en desplazamiento (Pagado con tarjeta)'),
        ('VEHICULO', 'Combustible / Transporte (50% IVA habitual salvo afectación exclusiva)'),
    ]

    autonomo = models.ForeignKey(PerfilAutonomo, on_delete=models.CASCADE, related_name='gastos')
    numero_factura_recibida = models.CharField(max_length=50, blank=True, null=True, verbose_name="Nº Factura / Ticket")
    proveedor_nombre = models.CharField(max_length=150)
    proveedor_nif = models.CharField(max_length=20, blank=True, null=True)
    fecha_gasto = models.DateField(default=datetime.date.today)
    concepto = models.CharField(max_length=255, default='Gasto profesional')
    
    # Archivo de imagen o PDF del ticket/factura
    imagen_justificante = models.FileField(upload_to='gastos_tickets/%Y/%m/', blank=True, null=True)
    tipo_documento = models.CharField(max_length=10, choices=TIPOS_DOCUMENTO, default='FACTURA')
    categoria = models.CharField(max_length=15, choices=CATEGORIAS_GASTO, default='GENERAL')
    
    # Importes económicos
    base_imponible = models.DecimalField(max_digits=10, decimal_places=2)
    porcentaje_iva = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('0.21'))
    cuota_iva = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    total_gasto = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Cálculo inteligente de lo que Hacienda realmente permite descontar
    iva_deducible = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    gasto_deducible_irpf = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    def calcular_deducciones(self):
        """Aplica la normativa fiscal española según tipo de documento y categoría"""
        if self.tipo_documento == 'TICKET':
            self.iva_deducible = Decimal('0.00')
            self.gasto_deducible_irpf = self.total_gasto
        else:
            if self.categoria == 'SUMINISTROS':
                factor = Decimal('0.09')
                self.iva_deducible = (self.cuota_iva * factor).quantize(Decimal('0.01'))
                self.gasto_deducible_irpf = (self.base_imponible * factor).quantize(Decimal('0.01'))
            elif self.categoria == 'VEHICULO':
                self.iva_deducible = (self.cuota_iva * Decimal('0.50')).quantize(Decimal('0.01'))
                self.gasto_deducible_irpf = (self.base_imponible * Decimal('0.50')).quantize(Decimal('0.01'))
            else:
                self.iva_deducible = self.cuota_iva
                self.gasto_deducible_irpf = self.base_imponible

    def save(self, *args, **kwargs):
        self.cuota_iva = (self.base_imponible * self.porcentaje_iva).quantize(Decimal('0.01'))
        self.total_gasto = self.base_imponible + self.cuota_iva
        self.calcular_deducciones()
        super().save(*args, **kwargs)

    @property
    def total_iva_soportado(self):
        """Mantiene compatibilidad con el cálculo del Dashboard devolviendo el IVA realmente deducible"""
        return self.iva_deducible

    @property
    def total_gasto_deducible(self):
        """Devuelve la base deducible en IRPF para el Modelo 130"""
        return self.gasto_deducible_irpf

    def __str__(self):
        return f"{self.proveedor_nombre} - {self.total_gasto} €"




    
