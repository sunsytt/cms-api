"""Plantillas incluidas. Se crean solas la primera vez y no se pueden editar (se duplican)."""

_LIGHT_BLOCKS = {
    "nota": {"bg": "#EFF6FF", "border": "#93C5FD"},
    "consejo": {"bg": "#F0FDF4", "border": "#86EFAC"},
    "advertencia": {"bg": "#FFFBEB", "border": "#FCD34D"},
    "cita": {"bg": "#F8FAFC", "border": "#C9D58B"},
}

BUILTIN_TEMPLATES = [
    {
        # Reproduce exactamente el diseño actual del blog.
        "slug": "clasico",
        "name": "Clásico",
        "description": "El diseño original del blog: limpio, con acento pistache.",
        "tokens": {
            "background": "#FFFFFF", "surface": "#F8FAFC", "text": "#0F172A", "muted": "#64748B",
            "accent": "#C9D58B", "link": "#5C6B2E", "border": "#E2E8F0",
            "heading_font": "Poppins", "body_font": "Inter",
            "base_size": 16, "line_height": 1.75, "content_width": 70, "radius": 8,
        },
        "blocks": _LIGHT_BLOCKS,
    },
    {
        "slug": "editorial",
        "name": "Editorial",
        "description": "Tipografía con serifas y fondo cálido, pensada para textos largos.",
        "tokens": {
            "background": "#FFFAE0", "surface": "#F7F0CC", "text": "#2B2A1E", "muted": "#6B6850",
            "accent": "#EEE59F", "link": "#7A5C10", "border": "#E4DAA0",
            "heading_font": "Playfair Display", "body_font": "Lora",
            "base_size": 18, "line_height": 1.9, "content_width": 66, "radius": 4,
        },
        "blocks": {
            "nota": {"bg": "#F1F5F9", "border": "#94A3B8"},
            "consejo": {"bg": "#EAF5E4", "border": "#75C97F"},
            "advertencia": {"bg": "#FBEFC8", "border": "#D9A400"},
            "cita": {"bg": "#F7F0CC", "border": "#B89B2D"},
        },
    },
    {
        "slug": "menta",
        "name": "Menta",
        "description": "Fondo verde muy suave y acento esmeralda.",
        "tokens": {
            "background": "#F0F7EA", "surface": "#E3EFD8", "text": "#1B2A1E", "muted": "#586B5B",
            "accent": "#75C97F", "link": "#2F7D3A", "border": "#CFE0C2",
            "heading_font": "Poppins", "body_font": "Inter",
            "base_size": 17, "line_height": 1.8, "content_width": 68, "radius": 16,
        },
        "blocks": {
            "nota": {"bg": "#E4F0F8", "border": "#7FB3D5"},
            "consejo": {"bg": "#DDF2DF", "border": "#75C97F"},
            "advertencia": {"bg": "#FFF6D6", "border": "#E0B72F"},
            "cita": {"bg": "#E3EFD8", "border": "#AAD480"},
        },
    },
    {
        "slug": "oscuro",
        "name": "Oscuro",
        "description": "Fondo oscuro con acento pistache; cómodo para leer de noche.",
        "tokens": {
            "background": "#0F172A", "surface": "#1E293B", "text": "#E2E8F0", "muted": "#94A3B8",
            "accent": "#C9D58B", "link": "#C9D58B", "border": "#334155",
            "heading_font": "Poppins", "body_font": "Inter",
            "base_size": 16, "line_height": 1.8, "content_width": 70, "radius": 12,
        },
        "blocks": {
            "nota": {"bg": "#1E293B", "border": "#475569"},
            "consejo": {"bg": "#14301F", "border": "#3F8F5A"},
            "advertencia": {"bg": "#3A2F12", "border": "#B8902B"},
            "cita": {"bg": "#1E293B", "border": "#C9D58B"},
        },
    },
    {
        "slug": "minimal",
        "name": "Minimalista",
        "description": "Blanco y negro, una sola tipografía y mucho aire.",
        "tokens": {
            "background": "#FFFFFF", "surface": "#F5F5F5", "text": "#111111", "muted": "#6B6B6B",
            "accent": "#111111", "link": "#111111", "border": "#E5E5E5",
            "heading_font": "Inter", "body_font": "Inter",
            "base_size": 17, "line_height": 1.8, "content_width": 62, "radius": 0,
        },
        "blocks": {
            "nota": {"bg": "#F5F5F5", "border": "#BDBDBD"},
            "consejo": {"bg": "#F5F5F5", "border": "#111111"},
            "advertencia": {"bg": "#FFF8E1", "border": "#111111"},
            "cita": {"bg": "#FFFFFF", "border": "#111111"},
        },
    },
]
