# __init__.py
def classFactory(iface):
    """Carrega a classe do plugin."""
    from .plugin import SapoNavegacaoGpsPlugin
    return SapoNavegacaoGpsPlugin(iface)
