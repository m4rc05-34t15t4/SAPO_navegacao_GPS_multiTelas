# 🐸 SAPO - Navegação GPS Multimapas para QGIS

O **SAPO - Navegação GPS Multimapas** é um plugin avançado desenvolvido para o **QGIS** focado em **navegação em campo, reambulação e apoio à tomada de decisão cartográfica**. O objetivo principal do plugin é permitir a navegação simultânea em múltiplos visores/telas secundárias independentes, com sincronização em tempo real da posição GPS, seleção individual de camadas de fundo (ex: Google Maps Road, Imagens de Satélite, Relevo) e controle flexível de zoom e visualização.

---

## 🌟 Funcionalidades Principais

- 🪟 **Múltiplas Janelas Independente (Multi-Visores)**:
  - Cada clique no plugin abre uma nova janela de mapa flutuante e independente (`Navegação GPS - Tela 1`, `Navegação GPS - Tela 2`, etc.).
  - Permite comparar diferentes visões cartográficas e camadas de fundo ao mesmo tempo.

- 📋 **Seleção Múltipla de Camadas por Tela**:
  - Lista interativa de camadas com caixa de seleção (`QListWidget`).
  - Escolha quais camadas específicas (vetoriais ou rasters) ficarão visíveis em cada janela secundária.
  - Botões de seleção rápida: `☑️ Todas`, `⬜ Nenhuma` e `🔄 Recarregar`.

- 📍 **Acompanhamento e Rastreamento GPS em Tempo Real**:
  - Sincronização automática com a conexão nativa de GPS do QGIS (`QgsGpsConnection` / `QgsGpsConnectionRegistry`).
  - Marcador de alta visibilidade (círculo duplo em destaque amarelo/vermelho + cruz interna) plotado em todas as telas abertas.
  - Opção **Centralizar no GPS** para manter o mapa acompanhando automaticamente a sua posição.

- 🎯 **Sincronismo de Escala e Zoom Panorâmico**:
  - Opção **Sincronizar com Tela Principal** para alinhar a navegação do visor secundário com o mapa do QGIS.
  - Botões de zoom rápido `🔍 +` e `🔍 -`.
  - Botão **🎯 Mesma Escala** para igualar instantaneamente a escala com a tela principal.

- ⌨️ **Atalhos de Teclado Inteligentes (Janela Focada)**:
  - <kbd>Shift</kbd> + <kbd>+</kbd> ou <kbd>Shift</kbd> + <kbd>=</kbd> : Aproximar Zoom (`Zoom In`).
  - <kbd>Shift</kbd> + <kbd>-</kbd> or <kbd>Shift</kbd> + <kbd>_</kbd> : Afastar Zoom (`Zoom Out`).
  - <kbd>F11</kbd> : Alternar modo Tela Cheia (*Fullscreen*).
  - <kbd>Esc</kbd> : Sair da Tela Cheia.
  - *Os atalhos atuam dinamicamente na última janela focada/clicada pelo usuário.*

- 🖐️ **Navegação Livre e Arraste por Gestos (Pan)**:
  - Ferramenta de arraste com o mouse ativa por padrão.
  - Desativação inteligente da trava de centralização automática sempre que o usuário arrasta o mapa manualmente.

- 🖥️ **Modo Tela Cheia (Fullscreen)**:
  - Oculta todos os botões e seletores com um clique, expandindo o mapa para tomar 100% da área da janela.
  - Botão flutuante discreto `❌ Sair da Tela Cheia (Esc)` posicionado sobre o mapa.

---

## 📁 Estrutura do Repositório

```text
Sapo_navegacao_gps/
├── __init__.py                # Inicializador do pacote do plugin QGIS
├── plugin.py                  # Gerenciador de inicialização e multi-janelas
├── metadata.txt               # Metadados do plugin QGIS (versão, autor, requisitos)
├── sapo_mapa.png              # Ícone oficial do plugin e da barra de ferramentas
├── gui/
│   ├── __init__.py            # Módulo de interface gráfica
│   └── navegacao_dock.py      # Widget da janela secundária, mapa independente e lógica de GPS
└── README.md                  # Documentação do projeto
```

---

## ⌨️ Tabela de Atalhos do Teclado

| Atalho | Ação | Descrição |
| :---: | :---: | :--- |
| <kbd>Shift</kbd> + <kbd>+</kbd> ou <kbd>Shift</kbd> + <kbd>=</kbd> | **Zoom In** | Aproxima o nível de zoom na janela focada |
| <kbd>Shift</kbd> + <kbd>-</kbd> ou <kbd>Shift</kbd> + <kbd>_</kbd> | **Zoom Out** | Afasta o nível de zoom na janela focada |
| <kbd>F11</kbd> | **Tela Cheia** | Oculta/exibe os controles da janela secundária |
| <kbd>Esc</kbd> | **Sair Tela Cheia** | Restaura os botões de controle |
| <kbd>Clique + Arraste</kbd> | **Pan Livre** | Desloca o mapa manualmente |

---

## 🚀 Guia de Instalação

1. **Localização da Pasta de Plugins do QGIS:**
   Copie a pasta `Sapo_navegacao_gps` para o diretório de plugins do perfil do seu QGIS:
   ```text
   C:\Users\<SeuUsuario>\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins\
   ```

2. **Ativação no QGIS:**
   - Abra o **QGIS** (versão 3.24 ou superior recomendada).
   - Acesse o menu **Complementos > Gerenciar e Instalar Complementos...**.
   - Na aba **Instalados**, busque por **SAPO - Navegação GPS Multimapas** e marque a caixa de seleção para ativá-lo.
   - O botão do plugin aparecerá na barra de ferramentas **Sapo Plugin**.

---

## 💻 Como Usar no QGIS

1. **Abrir Visores de Navegação:**
   - Clique no ícone do **SAPO** na barra de ferramentas `Sapo Plugin` para abrir uma nova janela de navegação secundária.
   - Clique novamente para abrir visores adicionais (`Tela 1`, `Tela 2`, etc.).

2. **Personalizar Camadas:**
   - Na lista de camadas da janela secundária, marque as caixas de seleção correspondentes às camadas que deseja visualizar naquele mapa.

3. **Navegar e Acompanhar o GPS:**
   - Conecte o dispositivo GPS através do painel de GPS nativo do QGIS.
   - O marcador em círculo vermelho/amarelo aparecerá instantaneamente em todas as telas secundárias abertas acompanhando o seu percurso.
   - Alterne o zoom via botões ou pelos atalhos <kbd>Shift</kbd> + <kbd>+</kbd> / <kbd>Shift</kbd> + <kbd>-</kbd> e pressione <kbd>F11</kbd> para navegar em tela cheia!

---

## 📜 Licença e Autor

- **Autor**: Marcos Batista Sgt Topo /13
- **Contato**: mbsj2007@hotmail.com
- **Finalidade**: Desenvolvido para apoio à navegação em campo, reambulação, edição e produção de geoinformação e produtos cartográficos.


