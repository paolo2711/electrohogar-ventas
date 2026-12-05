"""Lee la configuración que llega por variables de entorno."""
from urllib.parse import parse_qs, unquote, urlparse


def base_desde_url(url):
    """postgresql://usuario:clave@host:puerto/base?sslmode=require -> DATABASES['default']."""
    partes = urlparse(url)
    opciones = {clave: valores[-1] for clave, valores in parse_qs(partes.query).items()}
    return {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': partes.path.lstrip('/'),
        'USER': unquote(partes.username or ''),
        'PASSWORD': unquote(partes.password or ''),
        'HOST': partes.hostname or '',
        'PORT': str(partes.port or 5432),
        'OPTIONS': opciones,
        # neon apaga la base cuando no se usa: se revisa la conexion antes de reusarla
        'CONN_MAX_AGE': 60,
        'CONN_HEALTH_CHECKS': True,
    }
