import os
import json
from google import genai
from google.genai import types
from .reglamento_aeat import (
    validar_nif_nie_espanol,
    validar_iban_espanol,
    generar_expediente_oficial_alta,
)

GLOSARIO_INTERCULTURAL = """
EQUIVALENCIAS DE TÉRMINOS EXTRANJEROS A ESPAÑA (Úsalas para entender al cliente sin corregirlo bruscamente):
- RUT / RFC / CUIT / NIT / RUC / Cédula -> En España equivale al NIE (Número de Identidad de Extranjero) o DNI.
- Monotributo / Régimen Simplificado / Régimen de Incorporación Fiscal -> En España equivale al Régimen Especial de Trabajadores Autónomos (RETA) y Modelo 036.
- Clave interbancaria / CBU / Cuenta CLABE / Routing number -> En España se usa el código IBAN (empieza por ES + 22 dígitos).
- Afip / SAT / DIAN / SII -> En España es la Agencia Tributaria (Hacienda / AEAT).
- Seguro Social / IMSS / ESSALUD / EPS -> En España es la Tesorería General de la Seguridad Social (TGSS / RETA).
- Boleta de honorarios / Recibo por honorarios -> En España es la Factura con retención de IRPF (7% para nuevos autónomos).
"""

CAMPOS_REQUERIDOS = [
    ("autonomo_ultimos_2_anos", "¿Has estado dado de alta como autónomo en España en los últimos 2 años?", "Lo necesito para saber si puedes pedir la Tarifa Plana reducida de 80 €/mes en la Seguridad Social."),
    ("cobra_paro", "¿Estás cobrando actualmente alguna prestación por desempleo (paro) en España?", "Es fundamental comprobarlo porque, si cobras paro, debemos tramitar su capitalización o compatibilidad en el SEPE antes de darte de alta para que no lo pierdas."),
    ("categoria_actividad", "¿A qué actividad o trabajo te vas a dedicar exactamente?", "Con esto Python asignará tu código oficial de actividad (Epígrafe IAE) y calculará si llevas IVA o retención de IRPF."),
    ("ingresos_netos_mensuales", "¿Cuál es tu previsión aproximada de beneficios netos al mes (ingresos menos gastos)?", "La Seguridad Social utiliza esta estimación para ubicarte en el tramo de cotización correcto."),
    ("nombre_completo", "¿Cuál es tu nombre y apellidos completos tal como aparecen en tu documento de identidad?", "Los necesito para encabezar tus borradores oficiales ante Hacienda y la Seguridad Social."),
    ("nif_nie", "¿Cuál es tu número de NIE o DNI español?", "Es tu identificador fiscal obligatorio en España. Si aún no tienes NIE definitivo, dime qué documento tienes y te explico cómo proceder."),
    ("direccion_completa", "¿Cuál es tu dirección completa de residencia en España (calle, número, piso, código postal y ciudad)?", "Este será tu domicilio fiscal oficial en el Modelo 036 de Hacienda."),
    ("trabaja_desde_casa", "¿Vas a trabajar desde tu vivienda habitual o alquilarás un local u oficina?", "Si trabajas desde casa, podemos declarar un porcentaje de tu vivienda como espacio de trabajo para que te deduzcas parte de la luz, agua e internet."),
    ("clientes_union_europea", "¿Vas a facturar a empresas o clientes situados en otros países de la Unión Europea?", "Si tienes clientes en la UE, te daremos de alta en el Registro de Operadores Intracomunitarios (ROI) para emitir facturas sin IVA."),
    ("telefono", "¿Cuál es tu número de teléfono móvil en España?", "La Seguridad Social te enviará ahí los avisos y confirmaciones de tu alta."),
    ("email", "¿Cuál es tu correo electrónico personal?", "Ahí recibirás tus notificaciones oficiales y el resumen de tu expediente."),
    ("iban", "¿Cuál es tu número de cuenta bancaria española (IBAN que empieza por ES)?", "Es obligatorio para domiciliar el pago mensual de tu cuota de autónomo en la Seguridad Social."),
]


def procesar_chat_expediente(historial_mensajes: list, expediente_actual: dict) -> dict:
    """
    1. LLM extrae y traduce términos extranjeros al formato estándar de España.
    2. Python valida matemáticamente NIE e IBAN y controla qué campo falta.
    3. LLM conversa con calidez, explica términos y pide el siguiente dato.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return {
            "respuesta": "⚠️ Falta configurar GEMINI_API_KEY en el servidor.",
            "expediente": expediente_actual,
            "completado": False,
        }

    client = genai.Client(api_key=api_key)
    ultimo_mensaje_usuario = historial_mensajes[-1]["text"] if historial_mensajes else ""

    # FASE 1: EXTRACCIÓN INTELIGENTE CON COMPRENSIÓN INTERCULTURAL
    prompt_extractor = f"""
    Eres un extractor de datos fiscales experto en España y Latinoamérica.
    {GLOSARIO_INTERCULTURAL}

    Analiza toda la conversación y actualiza los datos que el usuario haya confirmado.
    Si un dato aún no se ha mencionado, déjalo en null.
    Para 'categoria_actividad', clasifica la profesión del usuario en UNA de estas claves exactas:
    - 'desarrollo_software'
    - 'diseno_marketing_consultoria'
    - 'comercio_minorista_tienda'
    - 'construccion_reformas_oficios'
    - 'hosteleria_restauracion'
    - 'formacion_ensenanza'
    - 'otra_actividad_empresarial'

    Si el usuario usa una palabra o expresión local de su país que no entiendes del todo, ponla en 'termino_dudoso_a_aclarar' para preguntarle amablemente a qué se refiere.

    Devuelve SOLO JSON válido con esta estructura:
    {{
      "autonomo_ultimos_2_anos": true | false | null,
      "cobra_paro": true | false | null,
      "categoria_actividad": string | null,
      "ingresos_netos_mensuales": number | null,
      "nombre_completo": string | null,
      "nif_nie": string | null,
      "direccion_completa": string | null,
      "trabaja_desde_casa": true | false | null,
      "clientes_union_europea": true | false | null,
      "telefono": string | null,
      "email": string | null,
      "iban": string | null,
      "termino_dudoso_a_aclarar": string | null
    }}
    """

    texto_chat = "\n".join([f"{m['role']}: {m['text']}" for m in historial_mensajes])

    extraccion = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=f"{prompt_extractor}\n\nCONVERSACIÓN:\n{texto_chat}",
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.0,
        ),
    )

    try:
        nuevos_datos = json.loads(extraccion.text)
    except Exception:
        nuevos_datos = {}

    # Actualizamos el expediente en Python conservando lo ya validado
    for clave, valor in nuevos_datos.items():
        if clave != "termino_dudoso_a_aclarar" and valor is not None:
            expediente_actual[clave] = valor

    # FASE 2: VALIDACIONES MATEMÁTICAS EN PYTHON PURO (NIE e IBAN)
    error_validacion_python = None

    if expediente_actual.get("nif_nie"):
        if not validar_nif_nie_espanol(expediente_actual["nif_nie"]):
            doc_erroneo = expediente_actual.pop("nif_nie")
            error_validacion_python = (
                f"El documento '{doc_erroneo}' no cumple con el formato o letra de control oficial del DNI/NIE en España (por ejemplo, un NIE empieza por X, Y o Z seguido de 7 números y una letra)."
            )

    if expediente_actual.get("iban"):
        if not validar_iban_espanol(expediente_actual["iban"]):
            iban_erroneo = expediente_actual.pop("iban")
            error_validacion_python = (
                f"El número de cuenta '{iban_erroneo}' no es un IBAN español válido (debe empezar por ES seguido de 22 dígitos y pasar la verificación bancaria)."
            )

    # Si cobra el paro, Python detiene el alta inmediatamente
    if expediente_actual.get("cobra_paro") is True:
        dictamen = generar_expediente_oficial_alta(expediente_actual)
        prompt_paro = f"""
        Eres el asesor cercano y empático de AutonoTax en España.
        El cliente nos acaba de decir que está cobrando prestación por desempleo (paro).
        Explícale con mucho cariño, claridad y tranquilidad que debemos hacer una pausa antes de darle de alta, usando exactamente esta información legal de Python:
        {json.dumps(dictamen['bloqueos_legales'], ensure_ascii=False)}
        Ofrécele orientación sobre cómo pedir el Pago Único o la compatibilización en el SEPE antes de continuar.
        """
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt_paro,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        return {"respuesta": resp.text, "expediente": expediente_actual, "completado": False}

    # Si hubo un error matemático de NIE o IBAN, pedir corrección con amabilidad
    if error_validacion_python:
        prompt_error = f"""
        Eres el asesor cercano y amable de AutonoTax en España.
        El cliente introdujo un dato que nuestro validador bancario/oficial detectó como incorrecto:
        {error_validacion_python}
        Explícale con mucha amabilidad qué pasó (sin hacerlo sentir mal, recordando que si viene de otro país los formatos cambian) y pídele que lo revise y vuelva a escribirlo.
        """
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt_error,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        return {"respuesta": resp.text, "expediente": expediente_actual, "completado": False}

    # Si el usuario usó un término local que el extractor marcó como dudoso
    termino_dudoso = nuevos_datos.get("termino_dudoso_a_aclarar")
    if termino_dudoso:
        prompt_aclaracion = f"""
        Eres el asesor cercano y empático de AutonoTax en España.
        El cliente mencionó el término '{termino_dudoso}'.
        Con mucha cordialidad, dile que como trabajamos con emprendedores de muchos países, quieres asegurarte de entender exactamente a qué actividad o trámite se refiere con '{termino_dudoso}' para asignarle el código fiscal correcto en España.
        """
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt_aclaracion,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        return {"respuesta": resp.text, "expediente": expediente_actual, "completado": False}

    # FASE 3: BUSCAR LA SIGUIENTE PREGUNTA PENDIENTE EN PYTHON
    siguiente_campo = None
    for clave, pregunta, motivo in CAMPOS_REQUERIDOS:
        if expediente_actual.get(clave) is None:
            siguiente_campo = (pregunta, motivo)
            break

    if siguiente_campo:
        pregunta_txt, motivo_txt = siguiente_campo
        prompt_conversacion = f"""
        Eres el asesor fiscal personal de AutonoTax en España. Tu trato es cálido, cercano, paciente y muy humano (como un asesor de confianza que ayuda a alguien que empieza su negocio o llega desde otro país).
        {GLOSARIO_INTERCULTURAL}

        Último mensaje del cliente: "{ultimo_mensaje_usuario}"

        INSTRUCCIONES:
        1. Responde con empatía y naturalidad a lo que acaba de decir el cliente. Si usó un término de otro país (ej. RUT, Monotributo, CBU), explícale brevemente y con amabilidad cómo se llama en España para que se sienta cómodo.
        2. Hazle ÚNICAMENTE esta siguiente pregunta: "{pregunta_txt}"
        3. Añade una frase breve explicándole para qué sirve este dato en su trámite: "{motivo_txt}"
        4. No hagas más de una pregunta a la vez.
        """
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt_conversacion,
            config=types.GenerateContentConfig(temperature=0.25),
        )
        return {"respuesta": resp.text, "expediente": expediente_actual, "completado": False}

    # FASE 4: EXPEDIENTE COMPLETO -> PYTHON GENERA LOS BORRADORES OFICIALES
    expediente_final = generar_expediente_oficial_alta(expediente_actual)
    prompt_cierre = f"""
    Eres el asesor fiscal personal de AutonoTax en España.
    ¡Felicita con entusiasmo al cliente! Ya tenemos todos sus datos validados y nuestro motor normativo en Python ha preparado sus borradores oficiales del Modelo 036 (Hacienda) y Alta en el RETA (Seguridad Social).
    Resume en viñetas claras los puntos clave calculados por Python:
    {json.dumps(expediente_final, ensure_ascii=False, indent=2)}
    Indícale que pulse el botón verde de abajo ("Revisar y Confirmar mi Alta Oficial") para verificar sus formularios rellenados y finalizar el trámite.
    """
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt_cierre,
        config=types.GenerateContentConfig(temperature=0.2),
    )
    return {
        "respuesta": resp.text,
        "expediente": expediente_actual,
        "expediente_oficial": expediente_final,
        "completado": True,
    }
