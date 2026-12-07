# -*- coding: utf-8 -*-
"""
Auto-tema: alinea los estilos de subtotal/total de los 4 reportes MIS al
color de marca YA configurado en cada empresa (Ajustes > Ajustes Generales
> Diseño del Documento -> res.company.primary_color), sin que nadie tenga
que editar el módulo por cliente.

Se ejecuta solo (post_init_hook) al instalar el módulo. Si el cliente
cambia su color de marca DESPUÉS de instalado, hay una acción contextual
en la ficha de la Empresa ("MBA: Sincronizar tema de reportes MIS con la
marca", ver data/ir_actions_server.xml) que vuelve a correr esta misma
lógica sin necesidad de tocar código ni la base de datos a mano.

Esa acción NO importa este archivo directamente: el código de una
ir.actions.server corre dentro del sandbox safe_eval de Odoo, que
prohibe cualquier import/from...import (opcodes IMPORT_NAME/IMPORT_FROM
bloqueados) por seguridad. Por eso la acción llama a un método normal de
modelo (res.company.action_resync_brand_theme(), ver models/res_company.py)
que sí puede importar este módulo con un import de Python normal, y ese
método es el que llama a _apply_brand_theme().

Si la empresa no tiene primary_color configurado (nunca abrió el asistente
de Diseño del Documento), no se toca nada: los reportes se quedan con la
paleta por defecto definida en data/mis_report_style.xml.
"""
import re


def _lighten_hex(hex_color, factor=0.85):
    """Mezcla hex_color con blanco. factor=0 -> color original,
    factor=1 -> blanco puro. 0.85 da un tinte claro apto para fondo de
    fila de subtotal sin perder legibilidad del texto."""
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
    r = round(r + (255 - r) * factor)
    g = round(g + (255 - g) * factor)
    b = round(b + (255 - b) * factor)
    return "#{:02X}{:02X}{:02X}".format(r, g, b)


def _pick_contrast_text(hex_color):
    """Texto blanco sobre colores oscuros, texto oscuro sobre colores
    claros, calculado por luminancia percibida (evita texto ilegible si
    el color de marca de un cliente futuro resulta ser claro/pastel)."""
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return "#FFFFFF" if luminance < 140 else "#1A1A1A"


def _apply_brand_theme(env, company=None):
    company = company or env.company
    primary = (company.primary_color or "").strip()
    if not re.match(r"^#[0-9A-Fa-f]{6}$", primary):
        # Sin color de marca configurado todavía: se deja la paleta por
        # defecto del módulo tal cual está en data/mis_report_style.xml.
        return

    style_total = env.ref(
        "mba_estados_financieros_mis.style_total", raise_if_not_found=False
    )
    style_subtotal = env.ref(
        "mba_estados_financieros_mis.style_subtotal", raise_if_not_found=False
    )
    style_subtotal_indent = env.ref(
        "mba_estados_financieros_mis.style_subtotal_indent",
        raise_if_not_found=False,
    )

    light_tint = _lighten_hex(primary, 0.85)
    text_color = _pick_contrast_text(primary)

    if style_total:
        style_total.write({"background_color": primary, "color": text_color})
    if style_subtotal:
        style_subtotal.write({"background_color": light_tint})
    if style_subtotal_indent:
        style_subtotal_indent.write({"background_color": light_tint})


def post_init_hook(env):
    _apply_brand_theme(env)
    _rename_reports(env)


# Reportes renombrados a la convención de Odoo Enterprise.
# Se aplican en los dos idiomas porque el nombre es un campo traducible: si se
# escribe sólo en en_US, la vista sigue mostrando la traducción vieja.
_RENOMBRES = {
    "mis_template_financial_report.report_bs": ("Balance de situación", "Balance Sheet"),
    "mis_template_financial_report.report_pl": ("Pérdidas y ganancias", "Profit and Loss"),
    "mba_estados_financieros_mis.report_bs_comparativo": ("Balance de situación (comparativo)", "Balance Sheet (comparative)"),
    "mba_estados_financieros_mis.report_pl_comparativo": ("Pérdidas y ganancias (comparativo)", "Profit and Loss (comparative)"),
    "mba_estados_financieros_mis.report_ventas": ("Pérdidas y ganancias - Ventas", "Profit and Loss - Sales"),
    "mba_estados_financieros_mis.report_efe": ("Estado de flujos de efectivo", "Statement of Cash Flows"),
    "mba_estados_financieros_mis.report_libro_mayor": ("Libro mayor", "General Ledger"),
    "mba_estados_financieros_mis.report_balance_general_tb": ("Balance general", "Trial Balance"),
    "mba_estados_financieros_mis.instance_balance_general_tb": ("Balance general", "Trial Balance"),
    "mba_estados_financieros_mis.report_patrimonio": ("Estado de Cambios en el Patrimonio", "Statement of Changes in Equity"),
    "mba_estados_financieros_mis.instance_libro_mayor": ("Libro mayor", "General Ledger"),
    "mba_estados_financieros_mis.instance_efe": ("Estado de flujos de efectivo", "Statement of Cash Flows"),
    "mba_estados_financieros_mis.instance_bs_comparativo_ejecutivo": ("Balance de situación - Comparativo", "Balance Sheet - Comparative"),
    "mba_estados_financieros_mis.instance_pl_comparativo_mensual": ("Pérdidas y ganancias - Comparativo mensual", "Profit and Loss - Monthly comparison"),
    "mba_estados_financieros_mis.instance_estado_resultados": ("Pérdidas y ganancias - Mensual", "Profit and Loss - Monthly"),
    "mba_estados_financieros_mis.instance_balance_general": ("Balance de situación - Mensual", "Balance Sheet - Monthly"),
    "mba_estados_financieros_mis.instance_estado_resultados_ventas": ("Pérdidas y ganancias - Ventas (mensual)", "Profit and Loss - Sales (monthly)"),
    "mba_estados_financieros_mis.instance_cambios_patrimonio": ("Estado de Cambios en el Patrimonio", "Statement of Changes in Equity"),
}


def _rename_reports(env):
    """Alinea los nombres de los reportes con los de Odoo Enterprise.

    Se escribe en TODAS las variantes de español cargadas (es_419, es_PA,
    es_ES...) porque los clientes de Panamá usan es_PA y Odoo no traduce
    entre variantes: si falta la del idioma activo, cae al nombre base (en_US)
    y el usuario ve el nombre en inglés.
    """
    # solo idiomas ACTIVOS: escribir en uno inactivo (es_AR, es_CL...) lanza
    # "Invalid language code" y corta el resto del renombrado
    codigos = env["res.lang"].search([("active", "=", True)]).mapped("code")
    espanoles = [c for c in codigos if c.startswith("es")]
    for xmlid, (es, en) in _RENOMBRES.items():
        rec = env.ref(xmlid, raise_if_not_found=False)
        if not rec:
            continue
        rec.with_context(lang="en_US").write({"name": en})
        for code in espanoles:
            rec.with_context(lang=code).write({"name": es})
