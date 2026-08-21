import os
from qgis.PyQt.QtCore import Qt, QObject
from qgis.PyQt.QtWidgets import QAction, QToolBar, QShortcut
from qgis.PyQt.QtGui import QIcon, QKeySequence

from .gui.navegacao_dock import SapoNavegacaoDock

class SapoNavegacaoGpsPlugin(QObject):

    def __init__(self, iface):
        """Construtor do plugin SAPO Navegação GPS."""
        super().__init__()
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.toolbar = None
        self.action_run = None
        self.docks = []
        self.last_active_dock = None
        self.global_shortcuts = []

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

        # Configurar Atalhos Globais na Janela Principal do QGIS
        self.setup_global_shortcuts()

    def setup_global_shortcuts(self):
        """Configura os atalhos globais direcionados para a última tela secundária focada."""
        shortcut_map = [
            ("Shift++", self.trigger_zoom_in),
            ("Shift+=", self.trigger_zoom_in),
            ("Shift+-", self.trigger_zoom_out),
            ("Shift+_", self.trigger_zoom_out),
            ("F11", self.trigger_fullscreen),
            ("Esc", self.trigger_exit_fullscreen),
            ("Shift+Tab", self.cycle_active_dock),
            ("Backtab", self.cycle_active_dock)
        ]

        for seq, callback in shortcut_map:
            sc = QShortcut(QKeySequence(seq), self.iface.mainWindow())
            sc.setContext(Qt.ApplicationShortcut)
            sc.activated.connect(callback)
            self.global_shortcuts.append(sc)

    def set_last_active_dock(self, dock):
        """Atualiza a referência da última janela secundária focada e atualiza os estilos visuais."""
        self.last_active_dock = dock
        self.update_dock_visual_indicators()

    def cycle_active_dock(self):
        """Alterna a ativação da próxima tela secundária via Shift + Tab."""
        if not self.docks:
            return
        
        current_dock = self.get_target_dock()
        if current_dock in self.docks:
            idx = self.docks.index(current_dock)
            next_idx = (idx + 1) % len(self.docks)
            next_dock = self.docks[next_idx]
        else:
            next_dock = self.docks[0]
            
        next_dock.activate_this_window()

    def update_dock_visual_indicators(self):
        """Aplica borda verde na tela secundária ativa para atalhos e cinza nas demais."""
        target = self.get_target_dock()
        for dock in self.docks:
            if dock:
                dock.set_active_style(dock == target)

    def get_target_dock(self):
        """Retorna a última janela secundária clicada/focada ou a primeira disponível."""
        if self.last_active_dock and self.last_active_dock in self.docks:
            return self.last_active_dock
        elif self.docks:
            return self.docks[-1]
        return None

    def trigger_zoom_in(self):
        dock = self.get_target_dock()
        if dock:
            dock.zoom_in_further()

    def trigger_zoom_out(self):
        dock = self.get_target_dock()
        if dock:
            dock.zoom_out_further()

    def trigger_fullscreen(self):
        dock = self.get_target_dock()
        if dock:
            dock.toggle_fullscreen()

    def trigger_exit_fullscreen(self):
        dock = self.get_target_dock()
        if dock:
            dock.exit_fullscreen_if_active()

    def create_new_window(self):
        """Cria e exibe SEMPRE uma nova janela independente de navegação multimapas."""
        count = len(self.docks) + 1
        dock = SapoNavegacaoDock(
            self.iface, 
            self.iface.mainWindow(), 
            on_close_callback=self.on_dock_closed,
            on_focus_callback=self.set_last_active_dock
        )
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
        dock.canvas.setFocus()

        # Guardar na lista de janelas ativas e definir como última ativa
        self.docks.append(dock)
        self.set_last_active_dock(dock)

    def on_dock_closed(self, dock):
        """Remover dock da lista interna quando fechado pelo usuário."""
        if dock in self.docks:
            self.docks.remove(dock)
        if self.last_active_dock == dock:
            new_target = self.docks[-1] if self.docks else None
            self.set_last_active_dock(new_target)
        else:
            self.update_dock_visual_indicators()

    def unload(self):
        """Remove o plugin e fecha todas as janelas ao desinstalar/desativar."""
        try:
            for sc in self.global_shortcuts:
                sc.deleteLater()
            self.global_shortcuts.clear()

            for dock in list(self.docks):
                if dock:
                    dock.cleanup()
                    self.iface.removeDockWidget(dock)
                    dock.deleteLater()
            self.docks.clear()
            self.last_active_dock = None

            if self.toolbar and self.action_run:
                self.toolbar.removeAction(self.action_run)
        except RuntimeError:
            pass
