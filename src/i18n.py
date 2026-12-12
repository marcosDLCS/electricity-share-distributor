"""Internationalization (i18n) module supporting English and Spanish localization for esd.

Organized into structured domain namespaces (app, cli, status, doctor, curate, weather, tables, export)
with dot-notation and legacy flat key access and guaranteed EN/ES parity.
"""

from __future__ import annotations

from enum import StrEnum

from src.config import get_language


class I18nNamespace(StrEnum):
    """Domain namespaces for structured localization."""

    APP = "app"
    CLI = "cli"
    STATUS = "status"
    DOCTOR = "doctor"
    CURATE = "curate"
    WEATHER = "weather"
    TABLES = "tables"
    EXPORT = "export"


STRUCTURED_TRANSLATIONS: dict[str, dict[str, dict[str, str]]] = {
    "en": {
        "app": {
            "app_subtitle": "Unified Community Energy Analytics & Collective PV Optimization CLI",
            "app_title": "☀️ ELECTRICITY SHARE DISTRIBUTOR (esd)",
            "overview_heading": "OVERVIEW",
            "overview_text": "Unified platform for residential community consumption analytics and collective PV\nallocation under RD 244/2019 & Orden TED/1247/2021. Audits input data health and\ncomputes optimal monthly, fortnight, and hourly β_i coefficients plus interactive reports.",
        },
        "cli": {
            "available_commands": "AVAILABLE COMMANDS",
            "cleaned_files": "Removed {count} file(s) from target directories.",
            "cleanup_aborted": "Cleanup aborted by user.",
            "cmd_calculate_desc": "Calculate optimal monthly, fortnight, and hourly shares (supports --refresh and --curate-only).",
            "cmd_clean_desc": "Remove generated data from .output, .curated, and .input/weather directories.",
            "cmd_config_desc": "Inspect or update persistent application configuration and directory paths.",
            "cmd_desc": "Description",
            "cmd_doctor_desc": "Audit input files to detect gaps, missing hourly intervals, and data inconsistencies.",
            "cmd_init_desc": "Initialize application directories, configure language preference, and persist settings.",
            "cmd_name": "Command",
            "err_lat_range": "Latitude must be between -90.0 and 90.0 (got {val}).",
            "err_lon_range": "Longitude must be between -180.0 and 180.0 (got {val}).",
            "help_workflow_body": (
                "  Collective PV Allocation & Community Analytics (RD 244/2019 & Orden TED/1247/2021):\n"
                "    esd init        Configure language, precision & directories\n"
                "    esd doctor      Audit consumption, solar PV & weather data health\n"
                "    esd calculate   Auto-curate + optimize -> 8 CSV/HTML files in .output/\n"
                "                    (--refresh updates cache; --curate-only skips opt)\n"
                "    esd config      Inspect or update settings in .esd_config.json\n"
                "    esd clean       Remove generated files from .output/.curated/weather\n"
                "  Global flags: -V/--version, -h/--help (run bare 'esd' for this guide)"
            ),
            "help_init_demo": "Populate workspace with the GDPR-safe synthetic demo community.",
            "help_workflow_heading": "QUICK WORKFLOW & OUTPUT DELIVERABLES",
            "init_clean_cleared": "Cleared {count} file(s) from .output",
            "init_clean_ready": "Ready & clean",
            "init_demo_next_steps": "Run 'esd doctor' then 'esd calculate'",
            "init_demo_seeded": "{count} synthetic files loaded (Madrid, 4 CUPS)",
            "init_lbl_demo": "Demo Data",
            "init_lbl_lang": "Language",
            "init_lbl_next": "Next Steps",
            "init_lbl_output": "Output Directory",
            "init_lbl_precision": "Share Precision",
            "init_lbl_timestamp": "Timestamp",
            "init_prec_desc": "{precision} decimal(s) (e.g. {example}, sums to 100%)",
            "init_reinit": "Workspace successfully re-initialized with language '{language}'.",
            "init_success": "Workspace successfully initialized with language '{language}'.",
            "init_title_reinit": "✓ Re-initialized Successfully",
            "init_title_success": "✓ Initialized Successfully",
            "msg_config_updated": "✓ Configuration updated successfully.",
            "no_files_cleaned": "No files found to clean in target directories.",
            "not_initialized_warning": "[warning]Warning: Workspace has not been initialized yet. Run 'esd init' to configure settings.[/warning]",
            "prompt_cleanup_confirm": "Are you sure you want to delete {count} files in {dir}?",
            "prompt_lang": "Select language preference ('en' for English, 'es' for Spanish)",
            "prompt_precision": "Select share percentage precision (0, 1, or 2 decimal places)",
        },
        "status": {
            "status_curating": "Reconciling and curating time-series data...",
            "status_doctor": "Scanning and verifying consumption and generation datasets...",
            "status_step_1": "Ingesting and verifying input datasets...",
            "status_step_2": "Reconciling inverter and solar time-series...",
            "status_step_3": "Solving RD 244/2019 LP optimization...",
            "status_step_4": "Generating multi-format deliverables...",
        },
        "doctor": {
            "doc_adv_clean": "[status.ok]• Dataset is clean and ready. You can safely run 'esd calculate'.[/status.ok]",
            "doc_adv_cons_gaps": "[warning]• Consumption Gaps:[/warning] {id} has {hours} missing hours. Download updated DATADIS CSV for complete billing periods.",
            "doc_adv_gen_gaps": "[warning]• Generation Gaps:[/warning] Huawei solar series has {hours} missing hours. Check inverter log exports.",
            "doc_adv_inactive": "[warning]• Inactive Meter:[/warning] {id} has {pct}% zero readings. In optimization, its β coefficient will be 0.00% to protect community solar energy.",
            "doc_adv_weather_coverage": "[warning]• Incomplete Weather Coverage:[/warning] Weather data does not fully cover the calculation period ({period}). Run 'esd calculate --refresh' for missing years.",
            "doc_adv_weather_gaps": "[warning]• Weather Gaps:[/warning] Open-Meteo weather series has {hours} missing hours. Re-run 'esd calculate --refresh' to re-fetch.",
            "doc_adv_weather_missing": "[warning]• Missing Weather Data:[/warning] No weather data found in {dir}. Run 'esd calculate --refresh' to download historical archives.",
            "doc_lbl_common_hours": "Common Hours:",
            "doc_lbl_healthy": "Healthy",
            "doc_lbl_overlap_range": "Overlap Date Range:",
            "doc_lbl_participating_cups": "Participating CUPS:",
            "doc_lbl_ready_calc": "Ready to Calculate:",
            "doc_lbl_zero_pct": "Zero %",
            "doc_more_gaps": "+{count} more gaps",
            "doc_no": "No",
            "doc_source_huawei": "Huawei PV Generation",
            "doc_source_weather": "Open-Meteo Weather",
            "doc_status_error": "✗ CRITICAL DATA ISSUES DETECTED",
            "doc_status_ok": "✓ ALL DATA HEALTHY & SYNCHRONIZED",
            "doc_status_warning": "⚠ DATA USABLE WITH DIAGNOSTIC WARNINGS",
            "doc_title_advice": "[title]💡 Actionable Diagnostic Insights[/title]",
            "doc_title_banner": "🩺 ESD DATA DOCTOR DIAGNOSTIC REPORT",
            "doc_title_consumption": "📥 Consumption Data Health per CUPS (DATADIS)",
            "doc_verbose_hint": "Use --verbose to view all",
            "doc_yes": "Yes",
            "lbl_date_range": "Date Range",
        },
        "curate": {
            "col_curated_cons": "Curated Demand (kWh)",
            "col_primary": "Primary",
            "col_reconciled_hours": "Reconciled",
            "col_use": "Use / Description",
            "curate_success_title": "✓ Curation & Data Reconciliation Complete",
            "lbl_reconciled_hours": "Reconciled Hours (Fake Zeros Fixed)",
            "lbl_recovered_kwh": "Recovered Hidden Consumption",
            "title_curate_summary": "✨ DATA RECONCILIATION & TIME-SERIES CURATION",
        },
        "weather": {
            "err_coords_required": "Coordinates are required: specify --latitude and --longitude, provide coordinates in cups.json, or configure them via 'esd config --latitude <lat> --longitude <lon>'.",
            "weather_lbl_cloud": "Cloud Cover",
            "weather_lbl_coords": "Coordinates",
            "weather_lbl_dest": "Destination File",
            "weather_lbl_period": "Observation Period",
            "weather_lbl_temp": "Temperature",
            "weather_lbl_year": "Year & Records",
            "weather_overwritten": "[warning](overwritten existing file)[/warning]",
        },
        "tables": {
            "col_annual_avg": "Annual Avg",
            "col_cov_rate": "Coverage %",
            "col_cups": "CUPS",
            "col_cups_desc": "CUPS / Use",
            "col_facility": "Facility",
            "lbl_cups_ref": "CUPS Ref",
            "col_month": "Month",
            "col_sc_rate": "Self-Cons %",
            "col_setting": "Setting",
            "col_strategy": "Strategy",
            "col_value": "Value",
            "col_yoy_var": "Var %",
            "desc_coefficients_matrix": "Regulatory allocation schedule (RD 244/2019) • Sum per month: 100%",
            "lbl_directory": "Directory",
            "lbl_doctor_files": "Files",
            "lbl_doctor_gap_end": "Gap End",
            "lbl_doctor_gap_start": "Gap Start",
            "lbl_doctor_gaps": "Gaps",
            "lbl_doctor_missing": "Missing",
            "lbl_doctor_readings": "Readings",
            "lbl_doctor_series": "Series",
            "lbl_doctor_source": "Source",
            "lbl_doctor_status": "Status",
            "lbl_license": "License",
            "lbl_peak_month": "Peak Month",
            "lbl_readings": "Readings",
            "lbl_solar_hours_cov": "Coverage (Solar Hours)",
            "lbl_solar_hours_demand": "Demand (Solar Hours)",
            "lbl_solar_hours_gen": "Solar Hours Gen",
            "lbl_source": "Source",
            "lbl_supply_points": "Supply Points (CUPS)",
            "lbl_total": "Total",
            "lbl_total_cons": "Total Community Demand",
            "lbl_total_gen": "Total PV Generation",
            "lbl_total_hours": "Analyzed Hours",
            "lbl_total_rd244": "TOTAL (RD 244/2019)",
            "lbl_total_sc": "Total Self-Consumed",
            "lbl_total_surplus": "Total Solar Surplus",
            "lbl_version": "Version",
            "note_incomplete_month": "* Incomplete month (excluded from %)",
            "title_cleanup": "🧹 Cleanup Summary",
            "title_coefficients_matrix": "📅 Suggested Electricity Distribution Share Matrix (β_i %)",
            "title_community_summary": "⚡ COLLECTIVE SELF-CONSUMPTION COMMUNITY SUMMARY",
            "title_config": "⚙️ Active Configuration",
            "title_doctor_gaps": "⚠️ Detected Missing Interval Gaps",
            "title_doctor_sources": "📊 Data Sources (Generation & Weather)",
            "title_monthly_consumption_yoy": "⚡ Monthly Community Consumption",
            "title_monthly_generation_yoy": "🌞 Monthly PV Generation",
            "title_weather": "☀️ OPEN-METEO HOURLY WEATHER INGESTION",
        },
        "export": {
            "export_footer_label": "Generated files",
            "export_success_title": "✓ Exports Generated Successfully",
        },
    },
    "es": {
        "app": {
            "app_subtitle": "Plataforma Unificada de Análisis de Consumo y Reparto Solar Colectivo",
            "app_title": "☀️ DISTRIBUIDOR DE ENERGÍA COMPARTIDA (esd)",
            "overview_heading": "DESCRIPCIÓN GENERAL",
            "overview_text": "Plataforma unificada para análisis de consumo comunitario y optimización de reparto FV\nbajo RD 244/2019 y Orden TED/1247/2021. Audita la calidad de los datos de entrada y\ncalcula coeficientes óptimos mensuales, quincenales y horarios β_i con informes interactivos.",
        },
        "cli": {
            "available_commands": "COMANDOS DISPONIBLES",
            "cleaned_files": "Se han eliminado {count} archivo(s) de los directorios de destino.",
            "cleanup_aborted": "Limpieza cancelada por el usuario.",
            "cmd_calculate_desc": "Calcular cuotas óptimas mensuales, quincenales y horarias (admite --refresh y --curate-only).",
            "cmd_clean_desc": "Eliminar datos generados de los directorios .output, .curated y .input/weather.",
            "cmd_config_desc": "Inspeccionar o actualizar la configuración persistente y las rutas de directorios.",
            "cmd_desc": "Descripción",
            "cmd_doctor_desc": "Auditar archivos de entrada para detectar huecos, intervalos faltantes e incoherencias de datos.",
            "cmd_init_desc": "Inicializar directorios, configurar preferencia de idioma y guardar ajustes.",
            "cmd_name": "Comando",
            "err_lat_range": "La latitud debe estar entre -90.0 y 90.0 (valor recibido: {val}).",
            "err_lon_range": "La longitud debe estar entre -180.0 y 180.0 (valor recibido: {val}).",
            "help_workflow_body": (
                "  Reparto Solar Colectivo y Analítica Comunitaria (RD 244/2019 y Orden TED/1247/2021):\n"
                "    esd init        Configurar idioma, precisión y directorios\n"
                "    esd doctor      Auditar salud de consumo, generación FV y clima\n"
                "    esd calculate   Auto-curado + optimización -> 8 archivos en .output/\n"
                "                    (--refresh actualiza caché; --curate-only solo curado)\n"
                "    esd config      Inspeccionar o actualizar ajustes en .esd_config.json\n"
                "    esd clean       Limpiar archivos generados de .output/.curated/clima\n"
                "  Flags globales: -V/--version, -h/--help ('esd' sin args abre esta guía)"
            ),
            "help_init_demo": "Poblar el espacio de trabajo con la comunidad demo sintética segura (RGPD).",
            "help_workflow_heading": "FLUJO RÁPIDO Y ENTREGABLES",
            "init_clean_cleared": "Se eliminaron {count} archivo(s) de .output",
            "init_clean_ready": "Listo y limpio",
            "init_demo_next_steps": "Ejecuta 'esd doctor' y 'esd calculate'",
            "init_demo_seeded": "{count} archivos sintéticos cargados (Madrid, 4 CUPS)",
            "init_lbl_demo": "Datos Demo",
            "init_lbl_lang": "Idioma",
            "init_lbl_next": "Siguientes Pasos",
            "init_lbl_output": "Directorio de salida",
            "init_lbl_precision": "Precisión de reparto",
            "init_lbl_timestamp": "Fecha y hora",
            "init_prec_desc": "{precision} decimal(es) (ej. {example}, suma 100%)",
            "init_reinit": "Espacio de trabajo reinicializado correctamente con idioma '{language}'.",
            "init_success": "Espacio de trabajo inicializado correctamente con idioma '{language}'.",
            "init_title_reinit": "✓ Reinicializado Correctamente",
            "init_title_success": "✓ Inicializado Correctamente",
            "msg_config_updated": "✓ Configuración actualizada correctamente.",
            "no_files_cleaned": "No se encontraron archivos para limpiar en los directorios de destino.",
            "not_initialized_warning": "[warning]Aviso: El espacio de trabajo aún no ha sido inicializado. Ejecute 'esd init' para configurarlo.[/warning]",
            "prompt_cleanup_confirm": "¿Está seguro de que desea eliminar {count} archivos en {dir}?",
            "prompt_lang": "Seleccione idioma preferido ('en' para inglés, 'es' para español)",
            "prompt_precision": "Seleccione precisión de porcentaje de reparto (0, 1 o 2 decimales)",
        },
        "status": {
            "status_curating": "Reconciliando y curando series temporales de datos...",
            "status_doctor": "Analizando y verificando conjuntos de datos de consumo y generación...",
            "status_step_1": "Ingestando y verificando datos de entrada...",
            "status_step_2": "Reconciliando series temporales del inversor...",
            "status_step_3": "Resolviendo optimización PL según RD 244/2019...",
            "status_step_4": "Generando entregables multiformato...",
        },
        "doctor": {
            "doc_adv_clean": "[status.ok]• Conjunto de datos limpio y listo. Puede ejecutar 'esd calculate' con total seguridad.[/status.ok]",
            "doc_adv_cons_gaps": "[warning]• Huecos en Consumo:[/warning] {id} tiene {hours} horas faltantes. Descargue un CSV actualizado de DATADIS para periodos de facturación completos.",
            "doc_adv_gen_gaps": "[warning]• Huecos en Generación:[/warning] La serie solar de Huawei tiene {hours} horas faltantes. Revise las exportaciones del inversor.",
            "doc_adv_inactive": "[warning]• Contador Inactivo:[/warning] {id} tiene un {pct}% de lecturas a cero. En la optimización, su coeficiente β será 0.00% para proteger la energía solar comunitaria.",
            "doc_adv_weather_coverage": "[warning]• Cobertura Meteorológica Incompleta:[/warning] Los datos meteorológicos no cubren todo el periodo de cálculo ({period}). Ejecute 'esd calculate --refresh' para los años faltantes.",
            "doc_adv_weather_gaps": "[warning]• Huecos Meteorológicos:[/warning] La serie meteorológica de Open-Meteo tiene {hours} horas faltantes. Vuelva a ejecutar 'esd calculate --refresh' para descargarla.",
            "doc_adv_weather_missing": "[warning]• Faltan Datos Meteorológicos:[/warning] No se encontraron archivos en {dir}. Ejecute 'esd calculate --refresh' para descargar el histórico.",
            "doc_lbl_common_hours": "Horas Comunes:",
            "doc_lbl_healthy": "Correcto",
            "doc_lbl_overlap_range": "Rango de Fechas:",
            "doc_lbl_participating_cups": "Puntos Suministro:",
            "doc_lbl_ready_calc": "Listo para Calcular:",
            "doc_lbl_zero_pct": "% Ceros",
            "doc_more_gaps": "+{count} huecos más",
            "doc_no": "No",
            "doc_source_huawei": "Gen. Solar FV Huawei",
            "doc_source_weather": "Met. Open-Meteo",
            "doc_status_error": "✗ DETECTADAS INCIDENCIAS CRÍTICAS EN LOS DATOS",
            "doc_status_ok": "✓ TODOS LOS DATOS CORRECTOS Y SINCRONIZADOS",
            "doc_status_warning": "⚠ DATOS UTILIZABLES CON AVISOS DE DIAGNÓSTICO",
            "doc_title_advice": "[title]💡 Recomendaciones y Diagnóstico[/title]",
            "doc_title_banner": "🩺 INFORME DE DIAGNÓSTICO ESD DATA DOCTOR",
            "doc_title_consumption": "📥 Estado de Datos de Consumo por CUPS (DATADIS)",
            "doc_verbose_hint": "Use --verbose para ver todos",
            "doc_yes": "Sí",
            "lbl_date_range": "Rango de Fechas",
        },
        "curate": {
            "col_curated_cons": "Demanda Curada (kWh)",
            "col_primary": "Principal",
            "col_reconciled_hours": "Reconciliadas",
            "col_use": "Uso / Descripción",
            "curate_success_title": "✓ Reconciliación y Curado de Datos Completado",
            "lbl_reconciled_hours": "Horas Reconciliadas (Ceros Falsos Corregidos)",
            "lbl_recovered_kwh": "Consumo Oculto Recuperado",
            "title_curate_summary": "✨ RECONCILIACIÓN Y CURADO DE SERIES TEMPORALES",
        },
        "weather": {
            "err_coords_required": "Se requieren coordenadas: especifique --latitude y --longitude, indique coordenadas en cups.json, o configúrelas con 'esd config --latitude <lat> --longitude <lon>'.",
            "weather_lbl_cloud": "Nubosidad",
            "weather_lbl_coords": "Coordenadas",
            "weather_lbl_dest": "Archivo de Destino",
            "weather_lbl_period": "Periodo de Observación",
            "weather_lbl_temp": "Temperatura",
            "weather_lbl_year": "Año y Registros",
            "weather_overwritten": "[warning](archivo existente sobrescrito)[/warning]",
        },
        "tables": {
            "col_annual_avg": "Media Anual",
            "col_cov_rate": "% Cob",
            "col_cups": "CUPS",
            "col_cups_desc": "CUPS / Uso",
            "col_facility": "Servicio",
            "lbl_cups_ref": "Ref. CUPS",
            "col_month": "Mes",
            "col_sc_rate": "% Auto",
            "col_setting": "Parámetro",
            "col_strategy": "Estrategia",
            "col_value": "Valor",
            "col_yoy_var": "Var. %",
            "desc_coefficients_matrix": "Acuerdo regulatorio de reparto (RD 244/2019) • Suma mensual: 100%",
            "lbl_directory": "Directorio",
            "lbl_doctor_files": "Archivos",
            "lbl_doctor_gap_end": "Fin Hueco",
            "lbl_doctor_gap_start": "Inicio Hueco",
            "lbl_doctor_gaps": "Huecos",
            "lbl_doctor_missing": "Faltante",
            "lbl_doctor_readings": "Lecturas",
            "lbl_doctor_series": "Serie",
            "lbl_doctor_source": "Origen",
            "lbl_doctor_status": "Estado",
            "lbl_license": "Licencia",
            "lbl_peak_month": "Mes Pico",
            "lbl_readings": "Lecturas",
            "lbl_solar_hours_cov": "Cobertura (Horas Sol)",
            "lbl_solar_hours_demand": "Demanda (Horas Sol)",
            "lbl_solar_hours_gen": "Gen. Horas Sol",
            "lbl_source": "Repositorio",
            "lbl_supply_points": "Puntos de Suministro (CUPS)",
            "lbl_total": "Total",
            "lbl_total_cons": "Demanda Total Comunidad",
            "lbl_total_gen": "Generación FV Total",
            "lbl_total_hours": "Horas Analizadas",
            "lbl_total_rd244": "TOTAL (RD 244/2019)",
            "lbl_total_sc": "Autoconsumo Total",
            "lbl_total_surplus": "Excedentes Totales a Red",
            "lbl_version": "Versión",
            "note_incomplete_month": "* Mes incompleto (excluido del %)",
            "title_cleanup": "🧹 Resumen de Limpieza",
            "title_coefficients_matrix": "📅 Matriz Sugerida de Coeficientes de Reparto (β_i %)",
            "title_community_summary": "⚡ RESUMEN DE LA COMUNIDAD DE AUTOCONSUMO COLECTIVO",
            "title_config": "⚙️ Configuración Activa",
            "title_doctor_gaps": "⚠️ Huecos e Intervalos Faltantes Detectados",
            "title_doctor_sources": "📊 Orígenes de Datos (Generación y Clima)",
            "title_monthly_consumption_yoy": "⚡ Consumo Mensual Comunitario",
            "title_monthly_generation_yoy": "🌞 Generación Solar Mensual",
            "title_weather": "☀️ INGESTA METEOROLÓGICA HORARIA OPEN-METEO",
        },
        "export": {
            "export_footer_label": "Archivos generados",
            "export_success_title": "✓ Informes Generados Correctamente",
        },
    },
}


def _build_translation_catalog() -> dict[str, dict[str, str]]:
    """Compile structured namespaces into flat catalog with dot-notation and flat key support."""
    catalog: dict[str, dict[str, str]] = {}
    for lang, namespaces in STRUCTURED_TRANSLATIONS.items():
        lang_catalog: dict[str, str] = {}
        for ns, entries in namespaces.items():
            for key, val in entries.items():
                lang_catalog[f"{ns}.{key}"] = val
                lang_catalog[key] = val
        catalog[lang] = lang_catalog
    return catalog


TRANSLATIONS: dict[str, dict[str, str]] = _build_translation_catalog()

MONTH_NAMES: dict[str, dict[int, str]] = {
    "en": {
        1: "January",
        2: "February",
        3: "March",
        4: "April",
        5: "May",
        6: "June",
        7: "July",
        8: "August",
        9: "September",
        10: "October",
        11: "November",
        12: "December",
    },
    "es": {
        1: "Enero",
        2: "Febrero",
        3: "Marzo",
        4: "Abril",
        5: "Mayo",
        6: "Junio",
        7: "Julio",
        8: "Agosto",
        9: "Septiembre",
        10: "Octubre",
        11: "Noviembre",
        12: "Diciembre",
    },
}

MONTH_NAMES_SHORT: dict[str, dict[int, str]] = {
    "en": {
        1: "Jan",
        2: "Feb",
        3: "Mar",
        4: "Apr",
        5: "May",
        6: "Jun",
        7: "Jul",
        8: "Aug",
        9: "Sep",
        10: "Oct",
        11: "Nov",
        12: "Dec",
    },
    "es": {
        1: "Ene",
        2: "Feb",
        3: "Mar",
        4: "Abr",
        5: "May",
        6: "Jun",
        7: "Jul",
        8: "Ago",
        9: "Sep",
        10: "Oct",
        11: "Nov",
        12: "Dic",
    },
}


def get_month_name(month: int, lang: str | None = None, short: bool = False) -> str:
    """Return the localized month name or 3-letter abbreviation for month 1..12."""
    selected_lang = (lang or get_language()).lower()
    norm_lang = "es" if selected_lang.startswith("es") else "en"
    mapping = MONTH_NAMES_SHORT if short else MONTH_NAMES
    return mapping[norm_lang].get(month, f"M{month:02d}")


def t(key: str, lang: str | None = None, **kwargs: object) -> str:
    """Retrieve translated message for a given key, interpolating any keyword arguments.

    Args:
        key: Unique string identifier for the message (namespaced or legacy flat key).
        lang: Language code ('en' or 'es'). If None, uses active configured language.
        **kwargs: Values to interpolate into the translated string template.

    Returns:
        Interpolated translated string.
    """
    selected_lang = (lang or get_language()).lower()
    if selected_lang not in TRANSLATIONS:
        selected_lang = "en"

    template = TRANSLATIONS[selected_lang].get(key)
    if template is None:
        template = TRANSLATIONS["en"].get(key, key)

    if kwargs:
        try:
            return template.format(**kwargs)
        except KeyError, ValueError:
            return template

    return template
