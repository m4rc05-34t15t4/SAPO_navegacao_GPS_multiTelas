import os
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QAction, QToolBar
from qgis.PyQt.QtGui import QIcon

from .gui.navegacao_dock import SapoNavegacaoDock

class SapoNavegacaoGpsPlugin:

    def __init__(self, iface):
        """Construtor do plugin SAPO Navegação GPS."""
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.toolbar = None
        self.action_run = None
        self.docks = []

    def initGui(self):
        """Inicializa o plugin e adiciona o botão na toolbar."""

        # Procurar se a toolbar "Sapo Plugin" já existe
        for tb in self.iface.mainWindow().findChildren(QToolBar):
            if tb.windowTitle() == "Sapo Plugin":
                self.toolbar = tb
                break

        # Se não existe, cria
        if not self.toolbar:
            self.toolbar = QToolBar("Sapo Plugin")
            self.toolbar.setStyleSheet("""
                QToolBar {
                    background-color: #90EE90;
                    border: 2px solid #32CD32;
                    padding: 5px;
                }
            """)
            self.iface.addToolBar(self.toolbar)

        from pathlib import Path
        def make_tooltip(title, icon_path):
            uri = Path(icon_path).as_uri()
            return f"<div style='text-align: center; padding: 4px;'><img src='{uri}' width='150' height='150'><br><b style='font-size: 12px;'>{title}</b></div>"
        
        # Criar botão do plugin
        icon_action_run = os.path.join(self.plugin_dir, 'sapo_mapa.png')
        self.action_run = QAction(QIcon(icon_action_run), "Abrir Nova Janela de Navegação GPS", self.iface.mainWindow())
        self.action_run.setToolTip(make_tooltip("Abrir Nova Janela de Navegação", icon_action_run))
        self.action_run.triggered.connect(self.create_new_window)

        # Adicionar o botão à toolbar
        self.toolbar.addAction(self.action_run)

    def create_new_window(self):
        """Cria e exibe SEMPRE uma nova janela independente de navegação multimapas."""
        count = len(self.docks) + 1
        dock = SapoNavegacaoDock(self.iface, self.iface.mainWindow())
        dock.setWindowTitle(f"Navegação GPS - Tela {count}")
        
        # Registrar como DockWidget e torná-lo flutuante por padrão (janela aberta)
        self.iface.addDockWidget(Qt.RightDockWidgetArea, dock)
        dock.setFloating(True)
        
        # Definir tamanho inicial agradável de janela independente
        dock.resize(600, 550)
        dock.show()
        dock.raise_()
        dock.activateWindow()
        dock.setFocus()

        # Guardar na lista de janelas ativas
        self.docks.append(dock)

    def unload(self):
        """Remove o plugin e fecha todas as janelas ao desinstalar/desativar."""
        try:
            for dock in self.docks:
                if dock:
                    self.iface.removeDockWidget(dock)
                    dock.deleteLater()
            self.docks.clear()

            if self.toolbar and self.action_run:
                self.toolbar.removeAction(self.action_run)
        except RuntimeError:
            pass
