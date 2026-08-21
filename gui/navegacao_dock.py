import os
from qgis.PyQt.QtCore import Qt, QSize
from qgis.PyQt.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, 
    QComboBox, QPushButton, QLabel, QCheckBox, QToolButton, QGroupBox
)
from qgis.PyQt.QtGui import QColor
from qgis.gui import QgsMapCanvas, QgsVertexMarker, QgsMapToolPan
from qgis.core import (
    QgsProject, QgsPointXY, QgsCoordinateTransform, 
    QgsCoordinateReferenceSystem, QgsRasterLayer
)

class SapoNavegacaoDock(QDockWidget):
    """
    DockWidget contendo uma segunda tela de mapa (canvas independente) 
    para apoiar a navegação em campo com zoom configurável e suporte a GPS.
    """
    def __init__(self, iface, parent=None):
        super().__init__("Navegação GPS - Tela Secundária", parent)
        self.iface = iface
        self.main_canvas = iface.mapCanvas()
        
        self.follow_gps = True
        self.follow_main_canvas = True
        self.gps_point = None

        self.init_ui()
        self.setup_connections()

    def init_ui(self):
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(5, 5, 5, 5)

        # Bar de Controles
        self.ctrl_box = QGroupBox("Controles do Visor Secundário")
        ctrl_layout = QVBoxLayout(self.ctrl_box)
        ctrl_layout.setContentsMargins(5, 5, 5, 5)

        # Seletor de Camadas Visíveis (Múltipla Seleção)
        layers_group_layout = QVBoxLayout()
        lbl_layers_header = QHBoxLayout()
        lbl_layers_header.addWidget(QLabel("<b>Camadas Visíveis na Tela:</b>"))
        
        btn_select_all = QToolButton()
        btn_select_all.setText("☑️ Todas")
        btn_select_all.setToolTip("Marcar todas as camadas")
        btn_select_all.clicked.connect(self.select_all_layers)
        lbl_layers_header.addWidget(btn_select_all)

        btn_deselect_all = QToolButton()
        btn_deselect_all.setText("⬜ Nenhuma")
        btn_deselect_all.setToolTip("Desmarcar todas as camadas")
        btn_deselect_all.clicked.connect(self.deselect_all_layers)
        lbl_layers_header.addWidget(btn_deselect_all)

        btn_refresh = QToolButton()
        btn_refresh.setText("🔄")
        btn_refresh.setToolTip("Atualizar lista de camadas")
        btn_refresh.clicked.connect(self.populate_layers)
        lbl_layers_header.addWidget(btn_refresh)

        layers_group_layout.addLayout(lbl_layers_header)

        # Lista de Camadas com Checkbox
        from qgis.PyQt.QtWidgets import QListWidget
        self.list_layers = QListWidget()
        self.list_layers.setMaximumHeight(110)
        self.list_layers.itemChanged.connect(self.on_layer_item_changed)
        layers_group_layout.addWidget(self.list_layers)

        ctrl_layout.addLayout(layers_group_layout)

        # Opções de Sincronismo
        sync_layout = QHBoxLayout()
        self.chk_follow_main = QCheckBox("Sincronizar com Tela Principal")
        self.chk_follow_main.setChecked(True)
        self.chk_follow_main.stateChanged.connect(self.on_toggle_follow_main)
        sync_layout.addWidget(self.chk_follow_main)

        self.chk_follow_gps = QCheckBox("Centralizar no GPS")
        self.chk_follow_gps.setChecked(True)
        self.chk_follow_gps.stateChanged.connect(self.on_toggle_follow_gps)
        sync_layout.addWidget(self.chk_follow_gps)

        ctrl_layout.addLayout(sync_layout)

        # Controles de Zoom Rápido e Ferramentas
        zoom_layout = QHBoxLayout()
        
        # Botão Zoom In (+) compacto
        self.btn_zoom_in = QPushButton("🔍 +")
        self.btn_zoom_in.setToolTip("Aproximar Zoom (Atalhos: Shift + / tecla +)")
        self.btn_zoom_in.clicked.connect(self.zoom_in_further)
        zoom_layout.addWidget(self.btn_zoom_in)

        # Botão Zoom Out (-) compacto
        self.btn_zoom_out = QPushButton("🔍 -")
        self.btn_zoom_out.setToolTip("Afastar Zoom (Atalhos: Shift - / tecla -)")
        self.btn_zoom_out.clicked.connect(self.zoom_out_further)
        zoom_layout.addWidget(self.btn_zoom_out)

        btn_zoom_sync = QPushButton("🎯 Mesma Escala")
        btn_zoom_sync.setToolTip("Igualar escala com o mapa principal")
        btn_zoom_sync.clicked.connect(self.match_main_scale)
        zoom_layout.addWidget(btn_zoom_sync)

        # Botão Fullscreen
        self.btn_fullscreen = QPushButton("🖥️ Tela Cheia")
        self.btn_fullscreen.setToolTip("Ocultar controles e expandir mapa (Atalho: F11)")
        self.btn_fullscreen.clicked.connect(self.toggle_fullscreen)
        zoom_layout.addWidget(self.btn_fullscreen)

        ctrl_layout.addLayout(zoom_layout)

        # Exibição de Escala / Zoom Atual
        self.lbl_scale = QLabel("<b>Escala Secundária:</b> 1:---")
        self.lbl_scale.setStyleSheet("color: #005580; font-size: 12px; padding-top: 2px;")
        ctrl_layout.addWidget(self.lbl_scale)

        layout.addWidget(self.ctrl_box)

        # Canvas Secundário do QGIS
        self.canvas = QgsMapCanvas(self)
        self.canvas.setCanvasColor(QColor(240, 240, 240))
        self.canvas.setDestinationCrs(self.main_canvas.mapSettings().destinationCrs())
        layout.addWidget(self.canvas, 1)

        # Configurar Atalhos de Teclado (Focados na janela ativada)
        from qgis.PyQt.QtWidgets import QShortcut
        from qgis.PyQt.QtGui import QKeySequence

        self.shortcuts = []
        for seq, callback in [
            ("Shift++", self.zoom_in_further),
            ("Shift+=", self.zoom_in_further),
            ("Shift+-", self.zoom_out_further),
            ("Shift+_", self.zoom_out_further),
            ("F11", self.toggle_fullscreen),
            ("Esc", self.exit_fullscreen_if_active)
        ]:
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(callback)
            self.shortcuts.append(sc)

        # Habilitar recebimento de Foco no Canvas e no Dock Widget
        self.setFocusPolicy(Qt.StrongFocus)
        self.canvas.setFocusPolicy(Qt.StrongFocus)
        self.canvas.installEventFilter(self)

        # Botão Flutuante discreto para Sair do Fullscreen (visível apenas em Fullscreen)
        self.btn_exit_fullscreen_floating = QPushButton("❌ Sair da Tela Cheia (Esc)", self.canvas)
        self.btn_exit_fullscreen_floating.setStyleSheet("""
            QPushButton {
                background-color: rgba(0, 0, 0, 180);
                color: white;
                border: 1px solid #ffffff;
                border-radius: 5px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: rgba(255, 0, 0, 200);
            }
        """)
        self.btn_exit_fullscreen_floating.move(10, 10)
        self.btn_exit_fullscreen_floating.clicked.connect(self.toggle_fullscreen)
        self.btn_exit_fullscreen_floating.hide()
        
        # Ferramenta de Arrastar com a Mão (Pan)
        self.pan_tool = QgsMapToolPan(self.canvas)
        self.canvas.setMapTool(self.pan_tool)
        self.pan_tool.setAction(None)
        
        # Conectar sinal de arraste manual e atualização de escala
        self.canvas.extentsChanged.connect(self.on_sec_canvas_user_pan)
        self.canvas.extentsChanged.connect(self.update_scale_label)

        layout.addWidget(self.canvas, 1)

        # Marcador GPS no Canvas Secundário (Círculo Duplo Vermelho/Amarelo de alta visibilidade)
        self.gps_marker = QgsVertexMarker(self.canvas)
        self.gps_marker.setColor(QColor(255, 0, 0))
        self.gps_marker.setFillColor(QColor(255, 255, 0))
        self.gps_marker.setIconType(QgsVertexMarker.ICON_CIRCLE)
        self.gps_marker.setIconSize(22)
        self.gps_marker.setPenWidth(4)
        self.gps_marker.hide()

        # Marcador de Centro (Cruz interna)
        self.gps_center_marker = QgsVertexMarker(self.canvas)
        self.gps_center_marker.setColor(QColor(0, 0, 0))
        self.gps_center_marker.setIconType(QgsVertexMarker.ICON_CROSS)
        self.gps_center_marker.setIconSize(14)
        self.gps_center_marker.setPenWidth(2)
        self.gps_center_marker.hide()

        container.setLayout(layout)
        self.setWidget(container)

        self.populate_layers()

    def eventFilter(self, obj, event):
        """Ativa o foco e traz a janela para frente quando o usuário clica sobre ela com o mouse."""
        from qgis.PyQt.QtCore import QEvent
        if event.type() == QEvent.MouseButtonPress:
            self.raise_()
            self.activateWindow()
            self.setFocus()
            self.canvas.setFocus()
        return super().eventFilter(obj, event)

    def enable_pan_tool(self):
        self.canvas.setMapTool(self.pan_tool)

    def on_sec_canvas_user_pan(self):
        """Desmarca o acompanhamento automático somente se o usuário clicar e arrastar com o mouse."""
        from qgis.PyQt.QtWidgets import QApplication
        # Verifica se o mouse está sob o canvas E se algum botão do mouse está sendo pressionado para arrastar
        if self.canvas.underMouse() and QApplication.mouseButtons() != Qt.NoButton:
            if self.chk_follow_main.isChecked():
                self.chk_follow_main.setChecked(False)
            if self.chk_follow_gps.isChecked():
                self.chk_follow_gps.setChecked(False)

    def update_scale_label(self):
        """Atualiza a exibição da escala numérica atual da tela secundária."""
        scale = round(self.canvas.scale())
        self.lbl_scale.setText(f"<b>Escala Secundária:</b> 1:{scale:,}".replace(",", "."))

    def populate_layers(self):
        """Preenche o QListWidget com todas as camadas do projeto e checkbox para seleção múltipla."""
        from qgis.PyQt.QtWidgets import QListWidgetItem
        
        self.list_layers.blockSignals(True)
        self.list_layers.clear()
        
        # Obter todas as camadas do projeto em ordem
        for layer in QgsProject.instance().mapLayers().values():
            if layer.isValid():
                item = QListWidgetItem(f"📌 {layer.name()}")
                item.setData(Qt.UserRole, layer.id())
                # Por padrão, marca todas as camadas como visíveis
                item.setCheckState(Qt.Checked)
                self.list_layers.addItem(item)
                
        self.list_layers.blockSignals(False)
        self.update_canvas_layers()

    def select_all_layers(self):
        """Marca todas as camadas na lista."""
        self.list_layers.blockSignals(True)
        for i in range(self.list_layers.count()):
            self.list_layers.item(i).setCheckState(Qt.Checked)
        self.list_layers.blockSignals(False)
        self.update_canvas_layers()

    def deselect_all_layers(self):
        """Desmarca todas as camadas na lista."""
        self.list_layers.blockSignals(True)
        for i in range(self.list_layers.count()):
            self.list_layers.item(i).setCheckState(Qt.Unchecked)
        self.list_layers.blockSignals(False)
        self.update_canvas_layers()

    def on_layer_item_changed(self, item):
        self.update_canvas_layers()

    def update_canvas_layers(self):
        """Atualiza o visor secundário exibindo APENAS as camadas marcadas com checkbox."""
        selected_layers = []
        
        for i in range(self.list_layers.count()):
            item = self.list_layers.item(i)
            if item.checkState() == Qt.Checked:
                layer_id = item.data(Qt.UserRole)
                layer = QgsProject.instance().mapLayer(layer_id)
                if layer:
                    selected_layers.append(layer)
        
        # Atualiza o canvas secundário com a lista de camadas marcadas
        self.canvas.setLayers(selected_layers)
        
        # Sincronizar CRS e centro do canvas principal para carregar o mapa de fundo corretamente
        self.canvas.setDestinationCrs(self.main_canvas.mapSettings().destinationCrs())
        self.canvas.setExtent(self.main_canvas.extent())
        self.canvas.refresh()
        self.canvas.setExtent(self.main_canvas.extent())
        self.canvas.refresh()

    def setup_connections(self):
        """Conecta eventos do mapa principal e do projeto ao visor secundário."""
        self.main_canvas.extentsChanged.connect(self.on_main_canvas_extents_changed)
        self.main_canvas.destinationCrsChanged.connect(self.on_crs_changed)
        QgsProject.instance().layersAdded.connect(self.populate_layers)
        QgsProject.instance().layersRemoved.connect(self.populate_layers)
        
        # Conectar ao dispositivo/detector de GPS do QGIS
        self.connect_gps()

        # Timer de polling contínuo (fallback de 500ms) para verificar atualizações de posição GPS
        from qgis.PyQt.QtCore import QTimer
        self.gps_timer = QTimer(self)
        self.gps_timer.setInterval(500)
        self.gps_timer.timeout.connect(self.poll_gps_position)
        self.gps_timer.start()

    def poll_gps_position(self):
        """Consulta periodicamente a posição do GPS do QGIS para atualizar a tela secundária."""
        try:
            # Opção A: Obter via conexão GPS do QGIS (iface)
            gps_conn = None
            if hasattr(self.iface, 'gpsConnection'):
                gps_conn = self.iface.gpsConnection()
            
            if not gps_conn:
                from qgis.core import QgsApplication
                reg = QgsApplication.gpsConnectionRegistry()
                if reg and reg.connections():
                    gps_conn = reg.connections()[0]

            if gps_conn:
                info = gps_conn.currentGPSInformation()
                self.on_gps_state_changed(info)
                return
        except Exception:
            pass

        # Opção B (Fallback): Se o QGIS estiver mostrando a posição na tela principal, 
        # sincronizar a posição do marcador GPS usando o centro da tela principal quando a opção de seguir estiver ativada
        try:
            if self.follow_main_canvas or self.follow_gps:
                main_center = self.main_canvas.center()
                if main_center:
                    self.update_gps_position(main_center)
        except Exception:
            pass

    def connect_gps(self):
        """Conecta com a conexão GPS ativa no QGIS."""
        # 1. Tentar conectar ao GPS Connection do iface
        try:
            if hasattr(self.iface, 'gpsConnection'):
                gps_conn = self.iface.gpsConnection()
                if gps_conn:
                    gps_conn.stateChanged.connect(self.on_gps_state_changed)
                    gps_conn.positionChanged.connect(self.on_gps_position_changed)
        except Exception:
            pass

        # 2. Tentar conectar via QgsApplication.gpsConnectionRegistry()
        try:
            from qgis.core import QgsApplication
            registry = QgsApplication.gpsConnectionRegistry()
            if registry:
                registry.connectionAdded.connect(self.on_gps_connection_added)
                for conn in registry.connections():
                    conn.stateChanged.connect(self.on_gps_state_changed)
                    conn.positionChanged.connect(self.on_gps_position_changed)
        except Exception:
            pass

    def on_gps_connection_added(self, conn):
        if conn:
            conn.stateChanged.connect(self.on_gps_state_changed)
            conn.positionChanged.connect(self.on_gps_position_changed)

    def on_gps_position_changed(self, point):
        """Recebe posições via sinal positionChanged."""
        if isinstance(point, QgsPointXY):
            crs_src = QgsCoordinateReferenceSystem("EPSG:4326")
            crs_dst = self.canvas.mapSettings().destinationCrs()
            xform = QgsCoordinateTransform(crs_src, crs_dst, QgsProject.instance())
            pt_map = xform.transform(point)
            self.update_gps_position(pt_map)

    def on_crs_changed(self):
        self.canvas.setDestinationCrs(self.main_canvas.mapSettings().destinationCrs())
        self.canvas.refresh()

    def on_main_canvas_extents_changed(self):
        if self.follow_main_canvas and not self.follow_gps:
            center = self.main_canvas.center()
            self.canvas.setCenter(center)
            self.canvas.refresh()

    def on_toggle_follow_main(self, state):
        self.follow_main_canvas = (state == Qt.Checked)
        if self.follow_main_canvas:
            self.on_main_canvas_extents_changed()

    def on_toggle_follow_gps(self, state):
        self.follow_gps = (state == Qt.Checked)
        if self.follow_gps and self.gps_point:
            self.canvas.setCenter(self.gps_point)
            self.canvas.refresh()

    def zoom_in_further(self):
        """Aplica zoom in na tela secundária (aproximar)."""
        self.canvas.zoomByFactor(1 / 1.5)

    def zoom_out_further(self):
        """Aplica zoom out na tela secundária (afastar)."""
        self.canvas.zoomByFactor(1.5)

    def match_main_scale(self):
        """Igualar escala do visor secundário ao visor principal."""
        self.canvas.zoomScale(self.main_canvas.scale())
        self.canvas.setCenter(self.main_canvas.center())
        self.canvas.refresh()

    def toggle_fullscreen(self):
        """Alterna o modo Tela Cheia (Fullscreen) escondendo os controles do mapa."""
        if self.ctrl_box.isVisible():
            self.ctrl_box.hide()
            self.btn_exit_fullscreen_floating.show()
            self.btn_fullscreen.setText("❌ Sair da Tela Cheia")
        else:
            self.ctrl_box.show()
            self.btn_exit_fullscreen_floating.hide()
            self.btn_fullscreen.setText("🖥️ Tela Cheia")

        self.canvas.updateGeometry()
        self.canvas.refresh()

    def exit_fullscreen_if_active(self):
        """Sair do modo Tela Cheia ao pressionar Esc se estiver oculto."""
        if not self.ctrl_box.isVisible():
            self.toggle_fullscreen()

    def update_gps_position(self, point_xy):
        """Atualiza a posição do ponto GPS no canvas secundário."""
        self.gps_point = point_xy
        self.gps_marker.setCenter(point_xy)
        self.gps_marker.show()
        self.gps_center_marker.setCenter(point_xy)
        self.gps_center_marker.show()

        if self.follow_gps:
            self.canvas.setCenter(point_xy)

        self.canvas.refresh()

    def on_gps_state_changed(self, gps_info):
        """Callback recebido das atualizações de GPS nativas do QGIS."""
        try:
            lon, lat = 0.0, 0.0
            if hasattr(gps_info, 'wgs84Solution'):
                sol = gps_info.wgs84Solution
                lon, lat = sol.longitude, sol.latitude
            elif hasattr(gps_info, 'longitude') and hasattr(gps_info, 'latitude'):
                lon, lat = gps_info.longitude, gps_info.latitude

            if lon != 0.0 and lat != 0.0:
                pt_wgs84 = QgsPointXY(lon, lat)
                crs_src = QgsCoordinateReferenceSystem("EPSG:4326")
                crs_dst = self.canvas.mapSettings().destinationCrs()
                xform = QgsCoordinateTransform(crs_src, crs_dst, QgsProject.instance())
                
                pt_map = xform.transform(pt_wgs84)
                self.update_gps_position(pt_map)
        except Exception:
            pass
