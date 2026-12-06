import re
from decimal import Decimal
from decimal import Decimal

# 1. CATÁLOGO NORMATIVO DE EPÍGRAFES IAE (HACIENDA - AEAT)
CATALOGO_EPIGRAFES_IAE = {
    "desarrollo_software": {
        "epigrafe": "763",
        "seccion": "2ª (Actividad Profesional)",
        "descripcion": "Programadores y Analistas de Informática",
        "iva_aplicable": Decimal("21.00"),
        "irpf_nuevo_autonomo": Decimal("7.00"),
        "irpf_general": Decimal("15.00"),
        "recargo_equivalencia": False,
        "lleva_retencion_en_factura": True,
    },
    "diseno_marketing_consultoria": {
        "epigrafe": "861 / 844",
        "seccion": "2ª (Actividad Profesional)",
        "descripcion": "Diseño, Publicidad, Relaciones Públicas y Consultoría",
        "iva_aplicable": Decimal("21.00"),
        "irpf_nuevo_autonomo": Decimal("7.00"),
        "irpf_general": Decimal("15.00"),
        "recargo_equivalencia": False,
        "lleva_retencion_en_factura": True,
    },
    "comercio_minorista_tienda": {
        "epigrafe": "651 / 659",
        "seccion": "1ª (Actividad Empresarial)",
        "descripcion": "Comercio al por menor de productos físicos al consumidor final",
        "iva_aplicable": Decimal("21.00"),
        "irpf_nuevo_autonomo": Decimal("0.00"),
        "irpf_general": Decimal("0.00"),
        "recargo_equivalencia": True,
        "lleva_retencion_en_factura": False,
    },
    "construccion_reformas_oficios": {
        "epigrafe": "504 / 505",
        "seccion": "1ª (Actividad Empresarial)",
        "descripcion": "Instalaciones, reformas, fontanería, electricidad y albañilería",
        "iva_aplicable": Decimal("21.00"),
        "irpf_nuevo_autonomo": Decimal("0.00"),
        "irpf_general": Decimal("0.00"),
        "recargo_equivalencia": False,
        "lleva_retencion_en_factura": False,
    },
    "hosteleria_restauracion": {
        "epigrafe": "671 / 672",
        "seccion": "1ª (Actividad Empresarial)",
        "descripcion": "Servicios de alimentación en restaurantes, cafeterías y bares",
        "iva_aplicable": Decimal("10.00"),
        "irpf_nuevo_autonomo": Decimal("0.00"),
        "irpf_general": Decimal("0.00"),
        "recargo_equivalencia": False,
        "lleva_retencion_en_factura": False,
    },
    "formacion_ensenanza": {
        "epigrafe": "826",
        "seccion": "2ª (Actividad Profesional)",
        "descripcion": "Personal docente de enseñanzas diversas (reglada exenta de IVA)",
        "iva_aplicable": Decimal("0.00"),
        "irpf_nuevo_autonomo": Decimal("7.00"),
        "irpf_general": Decimal("15.00"),
        "recargo_equivalencia": False,
        "lleva_retencion_en_factura": True,
    },
    "otra_actividad_empresarial": {
        "epigrafe": "A determinar según descripción exacta",
        "seccion": "1ª (Actividad Empresarial)",
        "descripcion": "Actividad empresarial general",
        "iva_aplicable": Decimal("21.00"),
        "irpf_nuevo_autonomo": Decimal("0.00"),
        "irpf_general": Decimal("0.00"),
        "recargo_equivalencia": False,
        "lleva_retencion_en_factura": False,
    }
}

# 2. TABLA OFICIAL DE TRAMOS DE COTIZACIÓN RETA (SEGURIDAD SOCIAL)
TRAMOS_CUOTA_RETA = [
    {"hasta": Decimal("670.00"), "cuota": Decimal("230.00")},
    {"hasta": Decimal("900.00"), "cuota": Decimal("260.00")},
    {"hasta": Decimal("1166.70"), "cuota": Decimal("275.00")},
    {"hasta": Decimal("1300.00"), "cuota": Decimal("291.00")},
    {"hasta": Decimal("1500.00"), "cuota": Decimal("294.00")},
    {"hasta": Decimal("1700.00"), "cuota": Decimal("294.00")},
    {"hasta": Decimal("1850.00"), "cuota": Decimal("350.00")},
    {"hasta": Decimal("2030.00"), "cuota": Decimal("370.00")},
    {"hasta": Decimal("2330.00"), "cuota": Decimal("390.00")},
    {"hasta": Decimal("2760.00"), "cuota": Decimal("415.00")},
    {"hasta": Decimal("3190.00"), "cuota": Decimal("440.00")},
    {"hasta": Decimal("3620.00"), "cuota": Decimal("465.00")},
    {"hasta": Decimal("4050.00"), "cuota": Decimal("490.00")},
    {"hasta": Decimal("6000.00"), "cuota": Decimal("530.00")},
    {"hasta": Decimal("9999999.00"), "cuota": Decimal("590.00")},
]


def calcular_cuota_seguridad_social(rendimiento_neto_mensual: Decimal, tiene_tarifa_plana: bool) -> Decimal:
    """Calcula la cuota exacta del RETA mediante condicionales y bucle for sobre la tabla oficial."""
    if tiene_tarifa_plana:
        return Decimal("80.00")

    for tramo in TRAMOS_CUOTA_RETA:
        if rendimiento_neto_mensual <= tramo["hasta"]:
            return tramo["cuota"]
    return Decimal("590.00")


def ejecutar_dictamen_alta_python(datos: dict) -> dict:
    """
    Motor determinista 100% Python.
    Recibe los parámetros estructurados del cliente y ejecuta todo el reglamento de alta.
    """
    bloqueos = []
    alertas = []
    modelos_obligatorios = []
    checklist_pasos = []

    # Regla 1: Incompatibilidad con prestación por desempleo (SEPE)
    if datos.get("cobra_paro") is True:
        bloqueos.append(
            "DETENER TRÁMITE DE ALTA: Estás cobrando el paro. Si te das de alta en Hacienda o Seguridad Social antes de pedir la Capitalización del Paro (Pago Único) o la compatibilización en el SEPE, perderás automáticamente toda la prestación pendiente."
        )

    # Regla 2: Evaluación de Tarifa Plana (Art. 38 ter Ley del Estatuto del Trabajo Autónomo)
    autonomo_reciente = bool(datos.get("autonomo_ultimos_2_anos", False))
    tiene_tarifa_plana = not autonomo_reciente

    ingresos_estimados = Decimal(str(datos.get("ingresos_netos_mensuales", 1000)))
    cuota_reta = calcular_cuota_seguridad_social(ingresos_estimados, tiene_tarifa_plana)

    if tiene_tarifa_plana:
        alertas.append(
            "BONIFICACIÓN TARIFA PLANA (80 €/mes): Cumples el requisito de no haber sido autónomo en los últimos 2 años (3 si ya la disfrutaste). Es obligatorio marcar la casilla de Tarifa Plana en el momento del alta en el RETA."
        )
    else:
        alertas.append(
            f"SIN TARIFA PLANA: Al haber estado de alta recientemente, cotizarás por tramos de ingresos reales. Para una estimación de {ingresos_estimados} €/mes netos, tu cuota RETA será de {cuota_reta} €/mes."
        )

    # Regla 3: Epígrafe IAE, IVA, Recargo de Equivalencia e IRPF
    categoria = datos.get("categoria_actividad", "otra_actividad_empresarial")
    regla_iae = CATALOGO_EPIGRAFES_IAE.get(categoria, CATALOGO_EPIGRAFES_IAE["otra_actividad_empresarial"])

    if regla_iae["recargo_equivalencia"]:
        alertas.append(
            "RECARGO DE EQUIVALENCIA OBLIGATORIO: Como comerciante minorista persona física, NO presentas Modelo 303 de IVA. Debes avisar por escrito a todos tus proveedores para que incluyan el recargo de equivalencia en sus facturas."
        )
    elif regla_iae["iva_aplicable"] > Decimal("0.00"):
        modelos_obligatorios.append(f"Modelo 303 (IVA trimestral al {regla_iae['iva_aplicable']}%)")
    else:
        alertas.append("ACTIVIDAD EXENTA DE IVA: No repercutes IVA en tus facturas ni presentas Modelo 303 (salvo operaciones intracomunitarias).")

    if regla_iae["lleva_retencion_en_factura"]:
        alertas.append(
            f"RETENCIÓN IRPF EN FACTURAS: Al ser actividad profesional (Sección 2ª IAE), aplica un {regla_iae['irpf_nuevo_autonomo']}% de retención IRPF cuando factures a empresas o autónomos españoles durante tus primeros 3 años. Si más del 70% de tus ingresos llevan retención, estás exento de presentar el Modelo 130."
        )

    modelos_obligatorios.append("Modelo 130 (Pago fraccionado trimestral de IRPF: 20% sobre beneficio neto, salvo exención por retenciones)")
    modelos_obligatorios.append("Modelo 100 (Declaración anual de la Renta)")

    # Regla 4: Orden legal de presentación
    checklist_pasos = [
        "Paso 1 (Seguridad Social): Tramitar alta en el RETA indicando fecha exacta de inicio y solicitando Tarifa Plana si aplica.",
        "Paso 2 (Hacienda - AEAT): Presentar el Modelo 036 el MISMO DÍA con la misma fecha de inicio y el epígrafe IAE correspondiente.",
        "Paso 3 (Facturación): No emitir ni recibir ninguna factura con fecha anterior al alta efectiva en ambos organismos."
    ]

    return {
        "apto_para_continuar": len(bloqueos) == 0,
        "bloqueos_legales": bloqueos,
        "epigrafe_iae": regla_iae["epigrafe"],
        "tipo_actividad": regla_iae["seccion"],
        "cuota_mensual_seguridad_social": f"{cuota_reta} €",
        "tarifa_plana_aplicable": tiene_tarifa_plana,
        "modelos_hacienda": modelos_obligatorios,
        "advertencias_normativas": alertas,
        "orden_de_tramitacion": checklist_pasos,
    }

import re
from decimal import Decimal

def validar_nif_nie_espanol(documento: str) -> bool:
    """Valida matemáticamente la letra oficial de control de un DNI o NIE en España."""
    if not documento:
        return False
    doc = documento.strip().upper().replace("-", "").replace(" ", "")
    tabla_letras = "TRWAGMYFPDXBNJZSQVHLCKE"
    
    if re.match(r"^[0-9]{8}[A-Z]$", doc):
        numero = int(doc[:8])
        return tabla_letras[numero % 23] == doc[8]
    elif re.match(r"^[XYZ][0-9]{7}[A-Z]$", doc):
        prefijo = {"X": "0", "Y": "1", "Z": "2"}[doc[0]]
        numero = int(prefijo + doc[1:8])
        return tabla_letras[numero % 23] == doc[8]
    return False

def validar_iban_espanol(iban: str) -> bool:
    """Valida la estructura y dígito de control de un IBAN español (ES + 22 dígitos)."""
    if not iban:
        return False
    iban_limpio = iban.strip().upper().replace(" ", "")
    if not re.match(r"^ES[0-9]{22}$", iban_limpio):
        return False
    reordenado = iban_limpio[4:] + "1428" + iban_limpio[2:4]
    return int(reordenado) % 97 == 1

def generar_expediente_oficial_alta(datos: dict) -> dict:
    """
    Construye el borrador oficial completo del Modelo 036 (AEAT) y Alta RETA (Seguridad Social)
    listo para que el usuario solo tenga que revisar y confirmar.
    """
    dictamen_base = ejecutar_dictamen_alta_python(datos)
    
    # Determinar afectación de vivienda (Art. 30.2.5ª Ley IRPF: 30% suministros sobre % metros afectos)
    trabaja_en_casa = bool(datos.get("trabaja_desde_casa", True))
    metros_afectos_pct = Decimal(str(datos.get("porcentaje_vivienda_afecta", 20))) if trabaja_en_casa else Decimal("100")
    deduccion_suministros_pct = (metros_afectos_pct * Decimal("0.30")).quantize(Decimal("0.01")) if trabaja_en_casa else Decimal("100.00")

    expediente = {
        "estado": "LISTO_PARA_FIRMA" if dictamen_base["apto_para_continuar"] else "BLOQUEADO",
        "bloqueos_legales": dictamen_base["bloqueos_legales"],
        "borrador_modelo_036_hacienda": {
            "titular_nombre": datos.get("nombre_completo"),
            "nif_nie": datos.get("nif_nie"),
            "domicilio_fiscal": datos.get("direccion_completa"),
            "epigrafe_iae": dictamen_base["epigrafe_iae"],
            "seccion_iae": dictamen_base["tipo_actividad"],
            "fecha_inicio_actividad": datos.get("fecha_inicio", "Primer día hábil siguiente"),
            "afectacion_inmueble": f"Vivienda habitual ({metros_afectos_pct}% afecto -> {deduccion_suministros_pct}% deducible en luz/agua/internet)" if trabaja_en_casa else "Local comercial / Oficina externa (100% afecto)",
            "regimen_iva": "Recargo de Equivalencia" if "RECARGO" in str(dictamen_base["advertencias_normativas"]) else "Régimen General IVA (Modelo 303)",
            "retencion_irpf": "7% (Nuevo autónomo profesional)" if "7.00%" in str(dictamen_base["advertencias_normativas"]) else "Sin retención (Modelo 130 trimestral)",
            "alta_roi_intracomunitario": bool(datos.get("clientes_union_europea", False)),
        },
        "borrador_alta_reta_seguridad_social": {
            "trabajador_nombre": datos.get("nombre_completo"),
            "nif_nie": datos.get("nif_nie"),
            "telefono": datos.get("telefono"),
            "email": datos.get("email"),
            "tarifa_plana_80_euros": dictamen_base["tarifa_plana_aplicable"],
            "cuota_mensual_estimada": dictamen_base["cuota_mensual_seguridad_social"],
            "base_ingresos_previstos": f"{datos.get('ingresos_netos_mensuales', 1000)} €/mes",
            "iban_domiciliacion": datos.get("iban"),
            "mutua_colaboradora": datos.get("mutua", "FREMAP (por defecto si no elige otra)"),
        },
        "advertencias_normativas": dictamen_base["advertencias_normativas"],
    }
    return expediente

