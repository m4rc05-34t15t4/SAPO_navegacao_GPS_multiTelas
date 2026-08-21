import os
from qgis.PyQt.QtCore import Qt, QSize, QTimer
from qgis.PyQt.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, 
    QComboBox, QPushButton, QLabel, QCheckBox, QToolButton, QGroupBox,
    QListWidget, QListWidgetItem, QShortcut
)
from qgis.PyQt.QtGui import QColor, QKeySequence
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
    def __init__(self, iface, parent=None, on_close_callback=None, on_focus_callback=None):
        super().__init__("Navegação GPS - Tela Secundária", parent)
        self.iface = iface
        self.main_canvas = iface.mapCanvas()
        self.on_close_callback = on_close_callback
        self.on_focus_callback = on_focus_callback

        
        self.follow_gps = True
        self.follow_main_canvas = True
        self.gps_point = None

        # Flag para evitar loops de sincronização entre visores
        self._updating_extent = False

        self.init_ui()
        self.setup_connections()

    def init_ui(self):
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(5, 5, 5, 5)

        # Barra de Controles
        self.ctrl_box = QGroupBox("Controles do Visor Secundário")
        self.ctrl_box_title_base = "Controles do Visor Secundário"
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

        # Canvas Secundário do QGIS otimizado para alta performance
        self.canvas = QgsMapCanvas(self)
        self.canvas.setCanvasColor(QColor(240, 240, 240))
        self.canvas.enableAntiAliasing(True)
        # Permite renderização assíncrona e em background para não travar a UI
        if hasattr(self.canvas, 'setParallelRenderingEnabled'):
            self.canvas.setParallelRenderingEnabled(True)
        if hasattr(self.canvas, 'setCachingEnabled'):
            self.canvas.setCachingEnabled(True)

        self.canvas.setDestinationCrs(self.main_canvas.mapSettings().destinationCrs())
        layout.addWidget(self.canvas, 1)

        # Habilitar recebimento de Foco no Canvas e no Dock Widget
        self.setFocusPolicy(Qt.StrongFocus)
        self.canvas.setFocusPolicy(Qt.StrongFocus)
        self.canvas.installEventFilter(self)

        # Botão Flutuante discreto para Sair do Fullscreen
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

        # Label/Badge Flutuante discreto indicando o Status de Ativação (visível em Fullscreen ou normal)
        self.lbl_status_floating = QLabel("🟢 ATIVA", self.canvas)
        self.lbl_status_floating.setStyleSheet("""
            QLabel {
                background-color: rgba(46, 164, 79, 220);
                color: white;
                border: 1px solid #ffffff;
                border-radius: 4px;
                padding: 4px 10px;
                font-weight: bold;
                font-size: 11px;
            }
        """)
        self.lbl_status_floating.move(230, 12)
        self.lbl_status_floating.hide()

        
        # Ferramenta de Arrastar com a Mão (Pan)
        self.pan_tool = QgsMapToolPan(self.canvas)
        self.canvas.setMapTool(self.pan_tool)
        self.pan_tool.setAction(None)
        
        # Conectar sinal de arraste manual e atualização de escala
        self.canvas.extentsChanged.connect(self.on_sec_canvas_user_pan)
        self.canvas.extentsChanged.connect(self.update_scale_label)

        # Marcador GPS no Canvas Secundário (Círculo Duplo Vermelho/Amarelo)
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
        """Ativa o foco quando o usuário clica e intercepta atalhos de teclado para a janela focada."""
        from qgis.PyQt.QtCore import QEvent
        
        if event.type() == QEvent.MouseButtonPress:
            self.activate_this_window()

        elif event.type() == QEvent.KeyPress:
            key = event.key()
            modifiers = event.modifiers()

            # Atalho: F11 (Alternar Tela Cheia)
            if key == Qt.Key_F11:
                self.toggle_fullscreen()
                return True
            
            # Atalho: Esc (Sair da Tela Cheia se estiver ativo)
            elif key == Qt.Key_Escape:
                if not self.ctrl_box.isVisible():
                    self.toggle_fullscreen()
                    return True

            # Atalhos de Zoom In: Shift + '+' ou Shift + '=' ou Tecla Plus do Keypad
            elif (modifiers & Qt.ShiftModifier and key in (Qt.Key_Plus, Qt.Key_Equal)) or key == Qt.Key_Plus:
                self.zoom_in_further()
                return True

            # Atalhos de Zoom Out: Shift + '-' ou Shift + '_' ou Tecla Minus do Keypad
            elif (modifiers & Qt.ShiftModifier and key in (Qt.Key_Minus, Qt.Key_Underscore)) or key == Qt.Key_Minus:
                self.zoom_out_further()
                return True

        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        """Suporte direto a eventos de teclado quando o dock widget está focado."""
        if self.eventFilter(self, event):
            event.accept()
        else:
            super().keyPressEvent(event)

    def activate_this_window(self):
        """Traz a janela para frente, define o foco ativo nela e notifica o gerenciador do plugin."""
        self.raise_()
        self.activateWindow()
        self.setFocus()
        self.canvas.setFocus()
        if self.on_focus_callback:
            self.on_focus_callback(self)

    def set_active_style(self, active):
        """Aplica uma borda visível colorida e indicador visual quando a janela é a detentora dos atalhos."""
        self.is_active_for_shortcuts = active
        title_name = self.windowTitle()
        
        if active:
            self.ctrl_box.setTitle(f"🟢 ATIVA PARA ATALHOS - {title_name}")
            self.ctrl_box.setStyleSheet("""
                QGroupBox {
                    font-weight: bold;
                    border: 2px solid #2ea44f;
                    border-radius: 6px;
                    margin-top: 6px;
                    background-color: rgba(46, 164, 79, 10);
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    subcontrol-position: top left;
                    padding: 2px 6px;
                    background-color: #2ea44f;
                    color: white;
                    border-radius: 3px;
                }
            """)
            self.lbl_status_floating.setText(f"🟢 {title_name} (ATIVA)")
            self.lbl_status_floating.setStyleSheet("""
                QLabel {
                    background-color: rgba(46, 164, 79, 230);
                    color: white;
                    border: 1.5px solid #ffffff;
                    border-radius: 4px;
                    padding: 4px 10px;
                    font-weight: bold;
                    font-size: 11px;
                }
            """)
            self.canvas.setStyleSheet("QgsMapCanvas { border: 2.5px solid #2ea44f; }")
        else:
            self.ctrl_box.setTitle(f"⚪ Visor Inativo - {title_name}")
            self.ctrl_box.setStyleSheet("""
                QGroupBox {
                    border: 1px solid #cccccc;
                    border-radius: 6px;
                    margin-top: 6px;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    subcontrol-position: top left;
                    padding: 2px 6px;
                    background-color: #e0e0e0;
                    color: #555555;
                    border-radius: 3px;
                }
            """)
            self.lbl_status_floating.setText(f"⚪ {title_name} (Inativa)")
            self.lbl_status_floating.setStyleSheet("""
                QLabel {
                    background-color: rgba(100, 100, 100, 200);
                    color: white;
                    border: 1px solid #ffffff;
                    border-radius: 4px;
                    padding: 4px 10px;
                    font-weight: bold;
                    font-size: 11px;
                }
            """)
            self.canvas.setStyleSheet("QgsMapCanvas { border: none; }")

        # Atualizar visibilidade do badge em Tela Cheia
        if not self.ctrl_box.isVisible():
            self.lbl_status_floating.show()
        else:
            self.lbl_status_floating.hide()





    def enable_pan_tool(self):
        self.canvas.setMapTool(self.pan_tool)

    def on_sec_canvas_user_pan(self):
        """Desmarca o acompanhamento automático somente se o usuário clicar e arrastar com o mouse."""
        from qgis.PyQt.QtWidgets import QApplication
        if self._updating_extent:
            return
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
        """
        Preenche o QListWidget respeitando estritamente a ordem de renderização (Layer Tree)
        da árvore de camadas do projeto principal.
        """
        self.list_layers.blockSignals(True)
        self.list_layers.clear()
        
        # Obter todas as camadas na ordem idêntica da árvore do projeto principal (do topo para o fundo)
        ordered_layers = QgsProject.instance().layerTreeRoot().layerOrder()
        
        for layer in ordered_layers:
            if layer and layer.isValid():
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
        """
        Atualiza o visor secundário exibindo APENAS as camadas marcadas com checkbox,
        mantendo a ordem exata da árvore do projeto principal (ordem de dominância visual).
        """
        selected_layer_ids = set()
        for i in range(self.list_layers.count()):
            item = self.list_layers.item(i)
            if item.checkState() == Qt.Checked:
                selected_layer_ids.add(item.data(Qt.UserRole))
        
        # Filtra a ordem oficial do projeto para manter a mesma ordem de sobreposição (z-order)
        ordered_project_layers = QgsProject.instance().layerTreeRoot().layerOrder()
        selected_layers = [l for l in ordered_project_layers if l.id() in selected_layer_ids and l.isValid()]
        
        # Atualiza o canvas secundário com a lista de camadas ordenada
        self.canvas.setLayers(selected_layers)
        
        # Sincronizar CRS e Extent de forma segura sem travamentos
        self._updating_extent = True
        try:
            self.canvas.setDestinationCrs(self.main_canvas.mapSettings().destinationCrs())
            self.canvas.setExtent(self.main_canvas.extent())
            self.canvas.refresh()
        finally:
            self._updating_extent = False

    def setup_connections(self):
        """Conecta eventos do mapa principal e do projeto ao visor secundário."""
        self.main_canvas.extentsChanged.connect(self.on_main_canvas_extents_changed)
        self.main_canvas.destinationCrsChanged.connect(self.on_crs_changed)
        
        # Sincronizar criação ou remoção de camadas no projeto QGIS
        QgsProject.instance().layersAdded.connect(self.populate_layers)
        QgsProject.instance().layersRemoved.connect(self.populate_layers)
        
        # Conectar ao dispositivo/detector de GPS do QGIS
        self.connect_gps()

        # Timer de polling suave (1000ms) com verificação de alteração de posição
        self.gps_timer = QTimer(self)
        self.gps_timer.setInterval(1000)
        self.gps_timer.timeout.connect(self.poll_gps_position)
        self.gps_timer.start()

    def poll_gps_position(self):
        """Consulta periodicamente a posição do GPS do QGIS sem forçar refresh se não houver mudança."""
        try:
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

        # Fallback: se o usuário optou por seguir a tela principal
        try:
            if self.follow_main_canvas or self.follow_gps:
                main_center = self.main_canvas.center()
                if main_center:
                    self.update_gps_position(main_center, force_refresh=True)
        except Exception:
            pass


    def connect_gps(self):
        """Conecta com a conexão GPS ativa no QGIS."""
        try:
            if hasattr(self.iface, 'gpsConnection'):
                gps_conn = self.iface.gpsConnection()
                if gps_conn:
                    gps_conn.stateChanged.connect(self.on_gps_state_changed)
                    gps_conn.positionChanged.connect(self.on_gps_position_changed)
        except Exception:
            pass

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
        if self._updating_extent:
            return
        if self.follow_main_canvas and not self.follow_gps:
            self._updating_extent = True
            try:
                center = self.main_canvas.center()
                self.canvas.setCenter(center)
                self.canvas.refresh()
            finally:
                self._updating_extent = False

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
        self._updating_extent = True
        try:
            self.canvas.zoomScale(self.main_canvas.scale())
            self.canvas.setCenter(self.main_canvas.center())
            self.canvas.refresh()
        finally:
            self._updating_extent = False

    def toggle_fullscreen(self):
        """Alterna o modo Tela Cheia (Fullscreen) escondendo os controles do mapa."""
        if self.ctrl_box.isVisible():
            self.ctrl_box.hide()
            self.btn_exit_fullscreen_floating.show()
            self.lbl_status_floating.show()
            self.btn_fullscreen.setText("❌ Sair da Tela Cheia")
        else:
            self.ctrl_box.show()
            self.btn_exit_fullscreen_floating.hide()
            self.lbl_status_floating.hide()
            self.btn_fullscreen.setText("🖥️ Tela Cheia")

        self.canvas.updateGeometry()
        self.canvas.refresh()


    def exit_fullscreen_if_active(self):
        """Sair do modo Tela Cheia ao pressionar Esc se estiver oculto."""
        if not self.ctrl_box.isVisible():
            self.toggle_fullscreen()

    def update_gps_position(self, point_xy, force_refresh=True):
        """Atualiza a posição do ponto GPS no canvas secundário."""
        self.gps_point = point_xy
        self.gps_marker.setCenter(point_xy)
        self.gps_marker.show()
        self.gps_center_marker.setCenter(point_xy)
        self.gps_center_marker.show()

        if self.follow_gps:
            self.canvas.setCenter(point_xy)

        if force_refresh:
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

    def cleanup(self):
        """Para timers, desconecta sinais e liberta recursos da memória."""
        if hasattr(self, 'gps_timer') and self.gps_timer:
            self.gps_timer.stop()
        
        try:
            self.main_canvas.extentsChanged.disconnect(self.on_main_canvas_extents_changed)
            self.main_canvas.destinationCrsChanged.disconnect(self.on_crs_changed)
            QgsProject.instance().layersAdded.disconnect(self.populate_layers)
            QgsProject.instance().layersRemoved.disconnect(self.populate_layers)
        except Exception:
            pass

    def closeEvent(self, event):
        """Trata o fechamento do Dock para garantir limpeza completa de memória e notificar o plugin."""
        self.cleanup()
        if self.on_close_callback:
            self.on_close_callback(self)
        event.accept()

