"""
Fenêtre principale de EPP Tester Platform.

Architecture :
- Panneau gauche : liste des profils avec indicateur de connexion
- Zone centrale : onglets de sessions EPP
- Console bas : logs en temps réel
- Menus : Fichier, Connexion, Aide
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QColor, QFont, QKeySequence, QTextCursor
from PyQt6.QtWidgets import (
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.utils.constants import EPP_RETURN_CODES, get_code_info
from src.utils.logger import get_logger

logger = get_logger("epp_tester.ui")

# Couleurs console
COLOR_SUCCESS = "#00ff00"   # vert — codes 1xxx
COLOR_ERROR = "#ff4444"     # rouge — codes 2xxx
COLOR_INFO = "#aaaaaa"      # gris — logs généraux
COLOR_SEND = "#4fc3f7"      # bleu clair — trames envoyées
COLOR_RECV = "#ffcc02"      # jaune — trames reçues

# Indicateurs de statut connexion
INDICATOR_CONNECTED = "● "
INDICATOR_DISCONNECTED = "● "


class MainWindow(QMainWindow):
    """Fenêtre principale EPP Tester Platform."""

    def __init__(self) -> None:
        super().__init__()
        self._setup_window()
        self._build_ui()
        self._build_menus()
        self._build_status_bar()
        self._refresh_profiles_from_db()
        logger.info("EPP Tester Platform démarré")

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def _setup_window(self) -> None:
        """Configure les propriétés de base de la fenêtre."""
        self.setWindowTitle("EPP Tester Platform v1.0")
        self.resize(1200, 800)
        self.setMinimumSize(900, 600)
        # Icône de la fenêtre (logo ETP)
        try:
            from src.ui.logo import create_etp_icon
            self.setWindowIcon(create_etp_icon(32))
        except Exception:
            pass

    def _build_ui(self) -> None:
        """Construit l'interface principale avec splitters."""
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)

        # Splitter principal horizontal (panneau gauche / zone centrale)
        self._h_splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- Panneau gauche : liste des profils ---
        left_panel = self._build_profile_panel()
        self._h_splitter.addWidget(left_panel)

        # --- Zone centrale : onglets de session ---
        self._tab_widget = self._build_tab_widget()
        self._h_splitter.addWidget(self._tab_widget)

        # Proportions : 220px à gauche, le reste au centre
        self._h_splitter.setSizes([220, 980])
        self._h_splitter.setStretchFactor(0, 0)
        self._h_splitter.setStretchFactor(1, 1)

        # Splitter vertical : zone principale / console logs
        self._v_splitter = QSplitter(Qt.Orientation.Vertical)
        self._v_splitter.addWidget(self._h_splitter)

        # --- Console logs bas ---
        self._console = self._build_console()
        self._v_splitter.addWidget(self._console)

        # Proportions : 60% / 40%
        self._v_splitter.setSizes([500, 300])
        self._v_splitter.setStretchFactor(0, 1)
        self._v_splitter.setStretchFactor(1, 0)

        main_layout.addWidget(self._v_splitter)

    def _build_profile_panel(self) -> QWidget:
        """Construit le panneau gauche avec la liste des profils."""
        panel = QWidget()
        panel.setMinimumWidth(180)
        panel.setMaximumWidth(320)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # Titre
        title = QLabel("Profils EPP")
        title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Liste des profils
        self._profile_list = QListWidget()
        self._profile_list.setToolTip(
            "Double-clic pour ouvrir une session\n"
            "Clic droit pour Modifier / Supprimer"
        )
        self._profile_list.itemDoubleClicked.connect(self._on_profile_double_click)
        self._profile_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._profile_list.customContextMenuRequested.connect(
            self._on_profile_context_menu
        )
        layout.addWidget(self._profile_list)

        # Légende indicateurs
        legend = QLabel(
            f'<span style="color:#00cc00">{INDICATOR_CONNECTED}</span>Connecté  '
            f'<span style="color:#888888">{INDICATOR_DISCONNECTED}</span>Déconnecté'
        )
        legend.setTextFormat(Qt.TextFormat.RichText)
        legend.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(legend)

        return panel

    def _build_tab_widget(self) -> QTabWidget:
        """Construit la zone d'onglets de sessions EPP."""
        tabs = QTabWidget()
        tabs.setTabsClosable(True)
        tabs.tabCloseRequested.connect(self._on_tab_close)

        # Onglet de bienvenue (non fermable)
        welcome = self._build_welcome_tab()
        tabs.addTab(welcome, "Bienvenue")
        tabs.tabBar().setTabButton(0, tabs.tabBar().ButtonPosition.RightSide, None)

        return tabs

    def _build_welcome_tab(self) -> QWidget:
        """Construit l'onglet de bienvenue avec logo et instructions."""
        from PyQt6.QtWidgets import QHBoxLayout
        from src.ui.logo import create_etp_pixmap

        widget = QWidget()
        outer = QVBoxLayout(widget)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # --- Bandeau logo + titre ---
        header = QWidget()
        header.setStyleSheet(
            "background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #0d47a1, stop:1 #1565c0);"
            "border-radius: 8px;"
        )
        hdr_layout = QHBoxLayout(header)
        hdr_layout.setContentsMargins(16, 12, 16, 12)

        logo_lbl = QLabel()
        try:
            logo_lbl.setPixmap(create_etp_pixmap(72))
        except Exception:
            logo_lbl.setText("EPP")
        hdr_layout.addWidget(logo_lbl)

        title_lbl = QLabel(
            "<span style='color:white; font-size:22px; font-weight:bold;'>"
            "EPP Tester Platform</span><br>"
            "<span style='color:#90caf9; font-size:12px;'>"
            "Test &amp; diagnostic du protocole EPP — RFC 5730/5731/5732/5734"
            "</span>"
        )
        title_lbl.setTextFormat(Qt.TextFormat.RichText)
        hdr_layout.addWidget(title_lbl)
        hdr_layout.addStretch()

        outer.addWidget(header)

        # --- Instructions ---
        instructions = QLabel(
            "<hr>"
            "<h3>Démarrage rapide</h3>"
            "<ol>"
            "<li><b>Fichier → Nouveau Profil</b> (Ctrl+N) : créer un profil de connexion</li>"
            "<li>Double-cliquer sur un profil pour ouvrir une session</li>"
            "<li>Clic droit sur un profil pour le <b>modifier</b> ou le <b>supprimer</b></li>"
            "<li><b>Connexion → Connecter</b> (Ctrl+L) : établir la connexion TLS</li>"
            "<li>Construire des commandes EPP et les envoyer — exporter en XML / JSON / Texte</li>"
            "</ol>"
            "<h3>Raccourcis clavier</h3>"
            "<ul>"
            "<li><b>Ctrl+N</b> : Nouveau profil</li>"
            "<li><b>Ctrl+L</b> : Connecter la session active</li>"
            "<li><b>Ctrl+Q</b> : Quitter</li>"
            "</ul>"
            "<hr>"
            "<p style='color:#888'>Les logs de session apparaissent dans la console ci-dessous.</p>"
        )
        instructions.setTextFormat(Qt.TextFormat.RichText)
        instructions.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        instructions.setWordWrap(True)
        instructions.setMargin(20)
        outer.addWidget(instructions)
        outer.addStretch()
        return widget

    def _build_console(self) -> QTextEdit:
        """Construit la console de logs (read-only, fond noir)."""
        console = QTextEdit()
        console.setReadOnly(True)
        console.setFont(QFont("Consolas", 9))
        console.setStyleSheet(
            "background-color: #1e1e1e; color: #aaaaaa; border: 1px solid #444;"
        )
        console.setMinimumHeight(100)
        console.setPlaceholderText("Console de logs EPP…")
        return console

    # ------------------------------------------------------------------
    # Menus
    # ------------------------------------------------------------------

    def _build_menus(self) -> None:
        """Construit la barre de menus."""
        menubar = self.menuBar()

        # Menu Fichier
        file_menu = menubar.addMenu("&Fichier")

        act_new_profile = QAction("&Nouveau Profil", self)
        act_new_profile.setShortcut(QKeySequence("Ctrl+N"))
        act_new_profile.setStatusTip("Créer un nouveau profil de connexion EPP")
        act_new_profile.triggered.connect(self._on_new_profile)
        file_menu.addAction(act_new_profile)

        file_menu.addSeparator()

        act_export = QAction("&Exporter historique…", self)
        act_export.setStatusTip("Exporter l'historique des sessions en CSV ou JSON")
        act_export.triggered.connect(self._on_export_history)
        file_menu.addAction(act_export)

        file_menu.addSeparator()

        act_settings = QAction("&Paramètres", self)
        act_settings.setStatusTip("Paramètres de l'application")
        act_settings.triggered.connect(self._on_settings)
        file_menu.addAction(act_settings)

        file_menu.addSeparator()

        act_quit = QAction("&Quitter", self)
        act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        act_quit.setStatusTip("Quitter l'application")
        act_quit.triggered.connect(self.close)
        file_menu.addAction(act_quit)

        # Action directe Test Ping (dans la barre de menus, pas de sous-menu)
        act_ping = QAction("⚡ Test Ping", self)
        act_ping.setStatusTip(
            "Envoyer un <hello> EPP sur la session active pour tester la connectivité"
        )
        act_ping.triggered.connect(self._on_ping)
        menubar.addAction(act_ping)

        # Menu Aide
        help_menu = menubar.addMenu("&Aide")

        act_manual = QAction("&Manuel d'utilisation", self)
        act_manual.setShortcut(QKeySequence("F1"))
        act_manual.setStatusTip("Afficher le manuel d'utilisation complet")
        act_manual.triggered.connect(self._on_show_manual)
        help_menu.addAction(act_manual)

        help_menu.addSeparator()

        act_epp_codes = QAction("&Codes EPP", self)
        act_epp_codes.setStatusTip("Afficher le dictionnaire des codes retour EPP")
        act_epp_codes.triggered.connect(self._on_show_epp_codes)
        help_menu.addAction(act_epp_codes)

        help_menu.addSeparator()

        act_about = QAction("À &propos", self)
        act_about.setStatusTip("À propos de EPP Tester Platform")
        act_about.triggered.connect(self._on_about)
        help_menu.addAction(act_about)

    # ------------------------------------------------------------------
    # Barre de statut
    # ------------------------------------------------------------------

    def _build_status_bar(self) -> None:
        """Construit la barre de statut permanente."""
        status_bar = self.statusBar()
        status_bar.setStyleSheet("QStatusBar { border-top: 1px solid #444; }")

        self._status_connection = QLabel("Déconnecté")
        self._status_connection.setStyleSheet("color: #888888; padding: 2px 8px;")

        self._status_last_code = QLabel("")
        self._status_last_code.setStyleSheet("padding: 2px 8px;")

        status_bar.addPermanentWidget(self._status_connection)
        status_bar.addPermanentWidget(QLabel("|"))
        status_bar.addPermanentWidget(self._status_last_code)

    # ------------------------------------------------------------------
    # API publique — console et statut
    # ------------------------------------------------------------------

    def log_to_console(self, message: str, color: str = COLOR_INFO) -> None:
        """Ajoute un message coloré à la console de logs.

        Args:
            message: texte à afficher
            color: couleur HTML (#rrggbb)
        """
        # Escape HTML pour éviter les injections
        safe_msg = (
            message.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        self._console.append(
            f'<span style="color:{color}">{safe_msg}</span>'
        )
        # Auto-scroll vers le bas
        self._console.moveCursor(QTextCursor.MoveOperation.End)

    def update_status(self, connected: bool, profile_name: str = "", code: int = 0) -> None:
        """Met à jour la barre de statut.

        Args:
            connected: True si une connexion est active
            profile_name: nom du profil connecté
            code: dernier code retour EPP (0 = aucun)
        """
        if connected:
            self._status_connection.setText(
                f'<span style="color:#00cc00">●</span> Connecté — {profile_name}'
            )
            self._status_connection.setTextFormat(Qt.TextFormat.RichText)
        else:
            self._status_connection.setText("● Déconnecté")
            self._status_connection.setStyleSheet("color: #888888; padding: 2px 8px;")

        if code:
            info = get_code_info(code)
            color = "#00cc00" if 1000 <= code < 2000 else "#ff4444"
            self._status_last_code.setText(
                f'<span style="color:{color}">Code {code}</span> — {info["description"]}'
            )
            self._status_last_code.setTextFormat(Qt.TextFormat.RichText)

    def refresh_profile_list(self, profiles: list[dict]) -> None:
        """Rafraîchit la liste des profils dans le panneau gauche.

        Args:
            profiles: liste de dicts avec 'name', 'connected' (bool)
        """
        self._profile_list.clear()
        for profile in profiles:
            name = profile.get("name", "?")
            connected = profile.get("connected", False)
            item = QListWidgetItem(name)
            if connected:
                item.setText(f"{INDICATOR_CONNECTED}{name}")
                item.setForeground(QColor("#00cc00"))
            else:
                item.setText(f"{INDICATOR_DISCONNECTED}{name}")
                item.setForeground(QColor("#888888"))
            item.setData(Qt.ItemDataRole.UserRole, profile)
            self._profile_list.addItem(item)

    # ------------------------------------------------------------------
    # Slots (actions)
    # ------------------------------------------------------------------

    def _on_new_profile(self) -> None:
        """Ouvre le dialogue de création de profil."""
        from src.ui.profile_dialog import ProfileDialog
        dialog = ProfileDialog(parent=self)
        if dialog.exec():
            self.log_to_console("Nouveau profil sauvegardé.", COLOR_SUCCESS)
            # Rafraîchir la liste depuis la DB
            self._refresh_profiles_from_db()

    def _on_export_history(self) -> None:
        """Exporte l'historique global des sessions."""
        from PyQt6.QtWidgets import QFileDialog
        from src.utils.export import export_to_csv, export_to_json, query_logs_from_db

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exporter l'historique EPP",
            "epp_history_global.csv",
            "CSV (*.csv);;JSON (*.json)",
        )
        if not file_path:
            return
        try:
            from pathlib import Path
            logs, profile_map = query_logs_from_db()
            output = Path(file_path)
            if file_path.endswith(".json"):
                count = export_to_json(logs, output, profile_map)
            else:
                count = export_to_csv(logs, output, profile_map)
            self.log_to_console(
                f"Export terminé : {count} enregistrement(s) → {file_path}",
                COLOR_SUCCESS
            )
        except RuntimeError:
            self.log_to_console("Base de données non initialisée.", COLOR_ERROR)
        except Exception as exc:
            self.log_to_console(f"Erreur d'export : {exc}", COLOR_ERROR)

    def _on_settings(self) -> None:
        self.log_to_console("Paramètres : non implémenté.", COLOR_INFO)

    def _get_active_session_tab(self):
        """Retourne le SessionTab actif, ou None si l'onglet courant n'en est pas un."""
        from src.ui.session_tab import SessionTab
        current = self._tab_widget.currentWidget()
        if isinstance(current, SessionTab):
            return current
        return None

    def _on_connect(self) -> None:
        """Connecte la session active, ou ouvre une nouvelle session depuis le profil sélectionné."""
        tab = self._get_active_session_tab()
        if tab:
            tab._on_connect()
            return
        # Aucune session active : ouvrir la session du profil sélectionné
        item = self._profile_list.currentItem()
        if item:
            self._on_profile_double_click(item)
        else:
            self.statusBar().showMessage(
                "Sélectionnez un profil ou ouvrez une session.", 3000
            )

    def _on_disconnect(self) -> None:
        """Déconnecte la session EPP active."""
        tab = self._get_active_session_tab()
        if tab:
            tab._on_disconnect()
        else:
            self.statusBar().showMessage("Aucune session active.", 3000)

    def _on_ping(self) -> None:
        """Envoie un <hello> EPP sur la session active."""
        tab = self._get_active_session_tab()
        if tab:
            from src.epp.commands import build_hello
            tab._xml_editor.setPlainText(build_hello())
            tab._on_send_command()
        else:
            self.log_to_console("Test ping : ouvrez une session d'abord.", COLOR_INFO)

    def _on_show_epp_codes(self) -> None:
        """Affiche le dictionnaire des codes retour EPP dans un onglet."""
        # Vérifie si l'onglet est déjà ouvert
        for i in range(self._tab_widget.count()):
            if self._tab_widget.tabText(i) == "Codes EPP":
                self._tab_widget.setCurrentIndex(i)
                return

        widget = self._build_epp_codes_tab()
        idx = self._tab_widget.addTab(widget, "Codes EPP")
        self._tab_widget.setCurrentIndex(idx)

    def _build_epp_codes_tab(self) -> QWidget:
        """Construit l'onglet du dictionnaire des codes EPP."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        text = QTextEdit()
        text.setReadOnly(True)
        text.setFont(QFont("Consolas", 9))

        html_parts = [
            "<h2>Dictionnaire des codes retour EPP</h2>"
            "<table border='1' cellpadding='4'>"
        ]
        html_parts.append(
            "<tr><th>Code</th><th>Description</th><th>Cause</th><th>Solution</th></tr>"
        )
        for code, info in sorted(EPP_RETURN_CODES.items()):
            if code < 2000:
                cell_bg = "#e8f5e9"
                cell_fg = "#1b5e20"
            else:
                cell_bg = "#f0f0f0"
                cell_fg = "#546e7a"
            html_parts.append(
                f"<tr>"
                f"<td style='background-color:{cell_bg};'>"
                f"<b style='color:{cell_fg}'>{code}</b></td>"
                f"<td>{info['description']}</td>"
                f"<td>{info['cause']}</td>"
                f"<td>{info['solution']}</td>"
                f"</tr>"
            )
        html_parts.append("</table>")
        text.setHtml("".join(html_parts))
        layout.addWidget(text)
        return widget

    def _on_show_manual(self) -> None:
        """Ouvre l'onglet du manuel d'utilisation (singleton)."""
        for i in range(self._tab_widget.count()):
            if self._tab_widget.tabText(i) == "Manuel d'utilisation":
                self._tab_widget.setCurrentIndex(i)
                return
        widget = self._build_manual_tab()
        idx = self._tab_widget.addTab(widget, "Manuel d'utilisation")
        self._tab_widget.setCurrentIndex(idx)

    def _build_manual_tab(self) -> QWidget:
        """Construit l'onglet du manuel d'utilisation complet."""
        from PyQt6.QtWidgets import QScrollArea
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        content = QTextEdit()
        content.setReadOnly(True)
        content.setFont(QFont("Segoe UI", 10))
        content.setStyleSheet("background:#1e1e1e; color:#d4d4d4; border:none;")

        html = """
<style>
  body  { font-family: 'Segoe UI', sans-serif; color:#d4d4d4; background:#1e1e1e; padding:16px; }
  h1    { color:#4fc3f7; border-bottom:2px solid #4fc3f7; padding-bottom:6px; }
  h2    { color:#81c784; margin-top:28px; border-left:4px solid #81c784; padding-left:10px; }
  h3    { color:#ffcc02; margin-top:16px; }
  code  { background:#2d2d2d; color:#ce9178; padding:2px 6px; border-radius:3px;
          font-family:Consolas,monospace; font-size:11px; }
  pre   { background:#2d2d2d; color:#9cdcfe; padding:12px; border-radius:6px;
          font-family:Consolas,monospace; font-size:11px; overflow-x:auto; }
  table { border-collapse:collapse; width:100%; margin:10px 0; }
  th    { background:#0d47a1; color:#fff; padding:8px 12px; text-align:left; }
  td    { padding:6px 12px; border-bottom:1px solid #333; }
  tr:hover td { background:#2a2a2a; }
  .tip  { background:#1b5e20; border-left:4px solid #4caf50; padding:8px 14px;
          border-radius:4px; margin:10px 0; }
  .warn { background:#4a2800; border-left:4px solid #ff9800; padding:8px 14px;
          border-radius:4px; margin:10px 0; }
  .info { background:#0d2d4a; border-left:4px solid #4fc3f7; padding:8px 14px;
          border-radius:4px; margin:10px 0; }
  .badge{ display:inline-block; padding:2px 8px; border-radius:3px; font-size:11px;
          font-weight:bold; color:#fff; margin:2px; }
</style>

<h1>📖 Manuel d'utilisation — EPP Tester Platform v1.0</h1>
<p>Application desktop Windows pour tester et diagnostiquer le protocole EPP
(<i>Extensible Provisioning Protocol</i>) — RFC 5730 / 5731 / 5732 / 5733 / 5734 / 3915.</p>

<!-- =====================================================================
     1. DÉMARRAGE RAPIDE
     ===================================================================== -->
<h2>1. Démarrage rapide</h2>

<table>
  <tr><th>Étape</th><th>Action</th><th>Raccourci</th></tr>
  <tr><td>1</td><td>Créer un profil de connexion</td><td><code>Ctrl+N</code> ou Fichier → Nouveau Profil</td></tr>
  <tr><td>2</td><td>Ouvrir une session</td><td>Double-clic sur le profil (panneau gauche)</td></tr>
  <tr><td>3</td><td>Connecter au serveur EPP</td><td>Bouton <b>Connecter</b> ou <code>Ctrl+L</code></td></tr>
  <tr><td>4</td><td>S'authentifier</td><td>Bouton <b>Login</b></td></tr>
  <tr><td>5</td><td>Envoyer une commande</td><td>Sélectionner dans la liste → <b>Construire XML →</b> → <b>Envoyer →</b></td></tr>
  <tr><td>6</td><td>Se déconnecter</td><td>Bouton <b>Logout</b> puis <b>Déconnecter</b></td></tr>
</table>

<!-- =====================================================================
     2. GESTION DES PROFILS
     ===================================================================== -->
<h2>2. Gestion des profils de connexion</h2>
<p>Un profil stocke les paramètres de connexion à un serveur EPP.
Le mot de passe est chiffré (AES-256 / Fernet) avant stockage en base SQLite.</p>

<h3>Créer ou modifier un profil</h3>
<p><b>Fichier → Nouveau Profil</b> (ou clic droit sur un profil → <i>Modifier</i>) :</p>
<table>
  <tr><th>Champ</th><th>Description</th><th>Exemple</th></tr>
  <tr><td>Nom du profil</td><td>Libellé libre affiché dans la liste</td><td>Production NIC-MG</td></tr>
  <tr><td>Hôte EPP</td><td>Adresse DNS ou IP du serveur EPP</td><td>epp.nic.mg</td></tr>
  <tr><td>Port</td><td>Port TCP — défaut RFC 5734 : 700</td><td>700</td></tr>
  <tr><td>Login</td><td>Identifiant registrar (clID)</td><td>REGISTRAR-001</td></tr>
  <tr><td>Mot de passe</td><td>Chiffré automatiquement</td><td>••••••••</td></tr>
  <tr><td>Certificat TLS</td><td>Chemin vers le fichier .pem / .crt (mTLS optionnel)</td><td>C:\\certs\\client.pem</td></tr>
  <tr><td>Clé privée</td><td>Chemin vers la clé .key / .pem (si certificat fourni)</td><td>C:\\certs\\client.key</td></tr>
  <tr><td>Environnement</td><td><code>sandbox</code> ou <code>production</code></td><td>sandbox</td></tr>
  <tr><td>Rôle EPP</td><td><code>registrar</code> ou <code>registry</code> — granularité des droits</td><td>registrar</td></tr>
  <tr><td>Tags</td><td>Étiquettes libres pour filtrer (séparées par virgule)</td><td>nic-mg, test</td></tr>
</table>
<div class="tip">Le bouton <b>Tester la connexion</b> envoie un &lt;hello&gt; EPP sans login pour vérifier l'accessibilité réseau.</div>

<!-- =====================================================================
     3. INTERFACE DE SESSION
     ===================================================================== -->
<h2>3. Interface de session EPP</h2>
<p>Chaque double-clic sur un profil ouvre un <b>onglet de session indépendant</b>.
Plusieurs profils peuvent être ouverts simultanément dans des onglets séparés.</p>

<h3>Barre d'outils de session</h3>
<table>
  <tr><th>Bouton</th><th>Action</th></tr>
  <tr><td><b>Connecter</b></td><td>Ouvre la connexion TLS et lit le &lt;greeting&gt; du serveur</td></tr>
  <tr><td><b>Déconnecter</b></td><td>Ferme proprement la connexion TCP/TLS</td></tr>
  <tr><td><b>Login</b></td><td>Envoie la commande &lt;login&gt; avec les credentials du profil</td></tr>
  <tr><td><b>Logout</b></td><td>Envoie &lt;logout&gt; et termine la session EPP</td></tr>
  <tr><td><b>Poll</b></td><td>Interroge la file de messages du serveur (poll:req)</td></tr>
  <tr><td><b>Valider XSD</b></td><td>Valide la syntaxe XML de la requête sans l'envoyer</td></tr>
  <tr><td><b>Exporter historique</b></td><td>Exporte les logs de session en CSV ou JSON</td></tr>
</table>

<h3>Panneau gauche — Constructeur de commandes</h3>
<p>Sélectionnez un type de commande dans la liste déroulante. Les champs du formulaire
s'adaptent dynamiquement. Cliquez <b>Construire XML →</b> pour générer la trame XML.</p>

<h3>Éditeur XML central — Commandes libres</h3>
<div class="info">
  <b>L'éditeur XML accepte n'importe quelle trame EPP.</b> Vous pouvez y saisir ou coller
  directement du XML EPP brut — y compris des commandes <b>absentes de la liste</b>
  (extensions propriétaires, commandes expérimentales, trames modifiées manuellement).
  Cliquez simplement <b>Envoyer →</b> après avoir saisi votre XML.
</div>
<p>Exemple de commande personnalisée collée directement dans l'éditeur :</p>
<pre>&lt;?xml version="1.0" encoding="UTF-8"?&gt;
&lt;epp xmlns="urn:ietf:params:xml:ns:epp-1.0"&gt;
  &lt;command&gt;
    &lt;info&gt;
      &lt;domain:info xmlns:domain="urn:ietf:params:xml:ns:domain-1.0"&gt;
        &lt;domain:name hosts="all"&gt;example.mg&lt;/domain:name&gt;
      &lt;/domain:info&gt;
    &lt;/info&gt;
    &lt;clTRID&gt;MON-TRID-CUSTOM&lt;/clTRID&gt;
  &lt;/command&gt;
&lt;/epp&gt;</pre>

<h3>Panneau droit — Réponse EPP</h3>
<p>La réponse du serveur s'affiche dans trois formats sélectionnables :</p>
<table>
  <tr><th>Format</th><th>Contenu</th></tr>
  <tr><td><b>XML</b></td><td>Trame XML brute reçue du serveur (credentials masqués)</td></tr>
  <tr><td><b>JSON</b></td><td>Réponse parsée : code, message, données métier</td></tr>
  <tr><td><b>Texte</b></td><td>Résumé lisible ligne par ligne</td></tr>
</table>
<p>Le bouton <b>Enregistrer…</b> exporte la dernière réponse dans le format choisi.</p>

<!-- =====================================================================
     4. COMMANDES EPP DISPONIBLES
     ===================================================================== -->
<h2>4. Commandes EPP disponibles</h2>

<h3>Session (RFC 5730)</h3>
<table>
  <tr><th>Commande</th><th>Description</th></tr>
  <tr><td><code>hello</code></td><td>Sollicite un &lt;greeting&gt; du serveur sans authentification</td></tr>
  <tr><td><code>login</code></td><td>Authentification + négociation des services (objURI / extURI)</td></tr>
  <tr><td><code>logout</code></td><td>Fin de session EPP</td></tr>
  <tr><td><code>poll:req</code></td><td>Lecture du prochain message dans la file serveur</td></tr>
  <tr><td><code>poll:ack</code></td><td>Acquittement d'un message par son ID</td></tr>
</table>

<h3>Domaine (RFC 5731)</h3>
<table>
  <tr><th>Commande</th><th>Paramètres clés</th></tr>
  <tr><td><code>domain:check</code></td><td>Noms (liste séparée par virgule)</td></tr>
  <tr><td><code>domain:info</code></td><td>Nom, mode hosts (all/del/sub/none), authInfo</td></tr>
  <tr><td><code>domain:create</code></td><td>Nom, durée, NS, registrant, contacts, authInfo</td></tr>
  <tr><td><code>domain:update</code></td><td>Ajout/retrait NS + contacts + statuts, nouveau authInfo</td></tr>
  <tr><td><code>domain:delete</code></td><td>Nom du domaine à supprimer</td></tr>
  <tr><td><code>domain:renew</code></td><td>Nom, date d'expiration courante, durée</td></tr>
  <tr><td><code>domain:transfer</code></td><td>Nom, opération (request/query/approve/reject/cancel), authInfo</td></tr>
</table>

<h3>Contact (RFC 5733)</h3>
<table>
  <tr><th>Commande</th><th>Paramètres clés</th></tr>
  <tr><td><code>contact:check</code></td><td>IDs (liste)</td></tr>
  <tr><td><code>contact:info</code></td><td>ID, authInfo</td></tr>
  <tr><td><code>contact:create</code></td><td>ID, nom, adresse, pays, email, téléphone, authInfo</td></tr>
  <tr><td><code>contact:update</code></td><td>ID, nouveau authInfo, statuts</td></tr>
  <tr><td><code>contact:delete</code></td><td>ID</td></tr>
</table>

<h3>Host / Nameserver (RFC 5732)</h3>
<table>
  <tr><th>Commande</th><th>Paramètres clés</th></tr>
  <tr><td><code>host:check</code></td><td>Noms (liste)</td></tr>
  <tr><td><code>host:info</code></td><td>Nom</td></tr>
  <tr><td><code>host:create</code></td><td>Nom, adresses IPv4 et/ou IPv6 (glue records)</td></tr>
  <tr><td><code>host:update</code></td><td>Ajout/retrait adresses IP, statuts, renommage</td></tr>
  <tr><td><code>host:delete</code></td><td>Nom (l'hôte ne doit plus être référencé)</td></tr>
</table>

<!-- =====================================================================
     5. EXTENSION RGP — GRACE PERIODS (RFC 3915)
     ===================================================================== -->
<h2>5. Extension RGP — Périodes de grâce (RFC 3915)</h2>
<p>RFC 3915 définit des périodes pendant lesquelles certaines opérations peuvent être
annulées ou inversées. Les statuts RGP apparaissent dans les réponses
<code>domain:info</code> sous forme de badges colorés.</p>

<h3>Les 7 statuts de période de grâce</h3>
<table>
  <tr><th>Statut</th><th>Durée</th><th>Déclencheur</th><th>Action possible</th></tr>
  <tr><td><span class="badge" style="background:#4caf50">addGracePeriod</span></td>
      <td>5 jours</td><td>domain:create</td><td>Supprimer sans frais</td></tr>
  <tr><td><span class="badge" style="background:#03a9f4">renewGracePeriod</span></td>
      <td>5 jours</td><td>domain:renew</td><td>Annuler le renouvellement</td></tr>
  <tr><td><span class="badge" style="background:#2196f3">autoRenewGracePeriod</span></td>
      <td>45 jours</td><td>Renouvellement auto</td><td>Supprimer sans frais supplémentaires</td></tr>
  <tr><td><span class="badge" style="background:#9c27b0">transferGracePeriod</span></td>
      <td>5 jours</td><td>domain:transfer</td><td>Annuler le transfert</td></tr>
  <tr><td><span class="badge" style="background:#ff9800">redemptionGracePeriod</span></td>
      <td>30 jours</td><td>domain:delete</td><td>Restaurer via restore:request</td></tr>
  <tr><td><span class="badge" style="background:#ff5722">pendingRestore</span></td>
      <td>7 jours</td><td>restore:request</td><td>Envoyer restore:report obligatoire</td></tr>
  <tr><td><span class="badge" style="background:#f44336">pendingDelete</span></td>
      <td>5 jours</td><td>Fin de rédemption</td><td>Aucune — suppression imminente</td></tr>
</table>

<h3>Flux de restauration d'un domaine supprimé</h3>
<pre>domain:delete → [redemptionGracePeriod 30j]
    └─ rgp:restore:request  → [pendingRestore 7j]
           └─ rgp:restore:report  → domaine restauré ✓
                                    (ou pendingDelete si délai dépassé)</pre>

<h3>Commandes RGP dans le constructeur</h3>
<table>
  <tr><th>Commande</th><th>Rôle</th><th>Description</th></tr>
  <tr><td><code>rgp:restore:request</code></td><td>Registrar</td>
      <td>Demande de restauration pendant la redemptionGracePeriod</td></tr>
  <tr><td><code>rgp:restore:report</code></td><td>Registrar</td>
      <td>Rapport de restauration obligatoire pendant la pendingRestore (7j)</td></tr>
</table>

<h3>Champs du rapport de restauration</h3>
<table>
  <tr><th>Champ</th><th>Contenu</th></tr>
  <tr><td>Données WHOIS pré-delete</td><td>Snapshot WHOIS du domaine avant la suppression</td></tr>
  <tr><td>Données WHOIS post-restore</td><td>Données WHOIS prévues après restauration</td></tr>
  <tr><td>Date suppression</td><td>Date/heure ISO 8601 de la suppression (ex: 2024-01-10T22:00:00.0Z)</td></tr>
  <tr><td>Date restauration</td><td>Date/heure ISO 8601 de la demande de restauration</td></tr>
  <tr><td>Motif restauration</td><td>Raison de la restauration (ex: "Registrant error")</td></tr>
  <tr><td>Déclaration 1</td><td>Attestation que la restauration est légitime (non spéculative)</td></tr>
  <tr><td>Déclaration 2</td><td>Attestation que les informations du rapport sont exactes</td></tr>
  <tr><td>Autres informations</td><td>Champ libre optionnel</td></tr>
</table>

<!-- =====================================================================
     6. EXTENSION FEE — TARIFICATION (RFC 8748)
     ===================================================================== -->
<h2>6. Extension Fee — Tarification (RFC 8748)</h2>
<p>L'extension <b>fee</b> (RFC 8748) permet d'interroger le tarif d'un domaine
<b>avant</b> de créer, renouveler ou transférer. Elle est envoyée conjointement avec
<code>domain:check</code> dans le bloc <code>&lt;extension&gt;</code>.</p>

<div class="info">
  <b>Namespace NIC-MG :</b> <code>urn:ietf:params:xml:ns:epp:fee-1.0</code>
  (variante avec <code>epp:</code> dans le chemin — différent du namespace RFC standard
  <code>urn:ietf:params:xml:ns:fee-1.0</code>).
</div>

<h3>Commande disponible</h3>
<table>
  <tr><th>Commande</th><th>Rôle</th><th>Description</th></tr>
  <tr><td><code>domain:check + fee</code></td><td>Registrar</td>
      <td>Interroge la disponibilité ET les tarifs en une seule requête</td></tr>
</table>

<h3>Format de la requête (structure plate NIC-MG)</h3>
<pre>&lt;epp xmlns="urn:ietf:params:xml:ns:epp-1.0"&gt;
  &lt;command&gt;
    &lt;check&gt;
      &lt;domain:check xmlns:domain="urn:ietf:params:xml:ns:domain-1.0"&gt;
        &lt;domain:name&gt;example.mg&lt;/domain:name&gt;
      &lt;/domain:check&gt;
    &lt;/check&gt;
    &lt;extension&gt;
      &lt;fee:check xmlns:fee="urn:ietf:params:xml:ns:epp:fee-1.0"&gt;
        &lt;fee:currency&gt;MGA&lt;/fee:currency&gt;
        &lt;fee:command name="create"&gt;
          &lt;fee:period unit="y"&gt;1&lt;/fee:period&gt;
        &lt;/fee:command&gt;
        &lt;fee:command name="renew"/&gt;
        &lt;fee:command name="transfer"/&gt;
        &lt;fee:command name="restore"/&gt;
      &lt;/fee:check&gt;
    &lt;/extension&gt;
    &lt;clTRID&gt;...&lt;/clTRID&gt;
  &lt;/command&gt;
&lt;/epp&gt;</pre>

<h3>Format de la réponse (fee:chkData)</h3>
<pre>&lt;fee:chkData xmlns:fee="urn:ietf:params:xml:ns:epp:fee-1.0"&gt;
  &lt;fee:currency&gt;MGA&lt;/fee:currency&gt;
  &lt;fee:cd avail="1"&gt;
    &lt;fee:objID&gt;example.mg&lt;/fee:objID&gt;
    &lt;fee:class&gt;standard&lt;/fee:class&gt;
    &lt;fee:command name="create"&gt;
      &lt;fee:period unit="y"&gt;1&lt;/fee:period&gt;
      &lt;fee:fee&gt;50000.00&lt;/fee:fee&gt;
    &lt;/fee:command&gt;
    &lt;fee:command name="renew"&gt;
      &lt;fee:period unit="y"&gt;1&lt;/fee:period&gt;
      &lt;fee:fee&gt;45000.00&lt;/fee:fee&gt;
    &lt;/fee:command&gt;
    &lt;fee:command name="transfer"&gt;&lt;fee:fee&gt;45000.00&lt;/fee:fee&gt;&lt;/fee:command&gt;
    &lt;fee:command name="restore"&gt;&lt;fee:fee&gt;80000.00&lt;/fee:fee&gt;&lt;/fee:command&gt;
  &lt;/fee:cd&gt;
&lt;/fee:chkData&gt;</pre>

<h3>Champs du constructeur</h3>
<table>
  <tr><th>Champ</th><th>Description</th><th>Défaut</th></tr>
  <tr><td>Noms (séparés ,)</td><td>Un ou plusieurs domaines à vérifier</td><td>—</td></tr>
  <tr><td>Devise</td><td>Code ISO 4217 de la devise</td><td><code>MGA</code></td></tr>
</table>
<p>Les 4 commandes tarifées (<code>create</code>, <code>renew</code>,
<code>transfer</code>, <code>restore</code>) sont incluses automatiquement.
Seul <code>create</code> porte un élément <code>fee:period</code> (format NIC-MG).</p>

<h3>Lecture du résultat</h3>
<p>Après réception, un tableau coloré s'affiche dans le panneau Réponse :</p>
<table>
  <tr><th>Colonne</th><th>Contenu</th></tr>
  <tr><td><span style="color:#4fc3f7;">Nom du domaine</span></td><td>✓ disponible / ✗ pris + classe tarifaire</td></tr>
  <tr><td>Période</td><td>Durée associée à la commande (1y, 1m…)</td></tr>
  <tr><td><span style="color:#ffcc02;">Tarif</span></td><td>Montant + devise (ex: 50000.00 MGA)</td></tr>
</table>

<!-- =====================================================================
     7. EXPORT ET HISTORIQUE (ancien §6)
     ===================================================================== -->
<h2>7. Export et historique</h2>
<p>Toutes les commandes envoyées et réponses reçues sont enregistrées en base SQLite
(credentials masqués).</p>
<table>
  <tr><th>Export</th><th>Accès</th><th>Contenu</th></tr>
  <tr><td>Historique session</td><td>Bouton <b>Exporter historique</b> dans la session</td><td>Logs de la session courante en CSV ou JSON</td></tr>
  <tr><td>Historique global</td><td><b>Fichier → Exporter historique…</b></td><td>Tous les logs de toutes les sessions</td></tr>
  <tr><td>Résultat unique</td><td>Bouton <b>Enregistrer…</b> dans le panneau Réponse</td><td>Dernière réponse en XML, JSON ou Texte</td></tr>
</table>

<!-- =====================================================================
     8. VALIDATION XSD
     ===================================================================== -->
<h2>8. Validation XSD</h2>
<p>Le bouton <b>Valider XSD</b> (barre d'outils de session) vérifie la trame XML
dans l'éditeur contre les schémas officiels RFC :</p>
<table>
  <tr><th>Schéma</th><th>RFC</th></tr>
  <tr><td>epp-1.0.xsd</td><td>RFC 5730 — protocole de base</td></tr>
  <tr><td>domain-1.0.xsd</td><td>RFC 5731 — objets domaine</td></tr>
  <tr><td>contact-1.0.xsd</td><td>RFC 5733 — objets contact</td></tr>
  <tr><td>host-1.0.xsd</td><td>RFC 5732 — objets host</td></tr>
  <tr><td>eppcom-1.0.xsd</td><td>RFC 5730 — types communs</td></tr>
  <tr><td>rgp-1.0.xsd</td><td>RFC 3915 — grace periods</td></tr>
  <tr><td>fee-1.0.xsd</td><td>RFC 8748 — tarification EPP (namespace NIC-MG)</td></tr>
</table>
<div class="warn">La validation XSD ne remplace pas le test réel sur le serveur.
Certains registres ont des contraintes supplémentaires non couvertes par les XSD standard.</div>

<!-- =====================================================================
     9. SÉCURITÉ
     ===================================================================== -->
<h2>9. Sécurité</h2>
<table>
  <tr><th>Mécanisme</th><th>Détail</th></tr>
  <tr><td>Chiffrement des mots de passe</td><td>Fernet (AES-256-CBC + HMAC-SHA256), clé dérivée PBKDF2HMAC</td></tr>
  <tr><td>Masquage des credentials</td><td>Les balises &lt;pw&gt;, &lt;newPW&gt;, &lt;authInfo&gt; sont masquées dans tous les logs</td></tr>
  <tr><td>Transport</td><td>TLS 1.2 minimum (RFC 5734). Certificat client mTLS optionnel</td></tr>
  <tr><td>Stockage</td><td>Base SQLite dans %APPDATA%\\EPP_Tester_Platform\\ — jamais de secret en clair</td></tr>
</table>

<!-- =====================================================================
     10. RACCOURCIS CLAVIER
     ===================================================================== -->
<h2>10. Raccourcis clavier</h2>
<table>
  <tr><th>Raccourci</th><th>Action</th></tr>
  <tr><td><code>F1</code></td><td>Ouvrir ce manuel</td></tr>
  <tr><td><code>Ctrl+N</code></td><td>Nouveau profil de connexion</td></tr>
  <tr><td><code>Ctrl+L</code></td><td>Connecter la session active</td></tr>
  <tr><td><code>Ctrl+Q</code></td><td>Quitter l'application</td></tr>
</table>

<!-- =====================================================================
     11. CODES RETOUR EPP
     ===================================================================== -->
<h2>11. Codes retour EPP</h2>
<table>
  <tr><th>Plage</th><th>Signification</th></tr>
  <tr><td><code>1000</code></td><td>Commande réussie</td></tr>
  <tr><td><code>1001</code></td><td>Réussie — action en attente (ex: transfert)</td></tr>
  <tr><td><code>1300</code></td><td>Poll — aucun message en attente</td></tr>
  <tr><td><code>1301</code></td><td>Poll — message(s) disponible(s)</td></tr>
  <tr><td><code>1500</code></td><td>Réussie — déconnexion en cours (logout)</td></tr>
  <tr><td><code>2xxx</code></td><td>Erreur — voir <b>Aide → Codes EPP</b> pour le détail complet</td></tr>
</table>

<p style="color:#666; margin-top:40px; font-size:11px;">
  EPP Tester Platform v1.0 — NIC-MG © 2024 |
  RFC 5730 · 5731 · 5732 · 5733 · 5734 · 3915 · 8748
</p>
"""
        content.setHtml(html)
        scroll.setWidget(content)
        return scroll

    def _on_about(self) -> None:
        """Affiche la boîte de dialogue À propos."""
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.about(
            self,
            "À propos — EPP Tester Platform",
            "<h3>EPP Tester Platform v1.0</h3>"
            "<p>Application desktop Windows pour tester et diagnostiquer "
            "le protocole EPP (RFC 5730/5731/5732/5734).</p>"
            "<p><b>Stack :</b> Python 3.11+, PyQt6, SQLite, lxml, cryptography</p>"
            "<p>© 2024 — NIC-MG</p>",
        )

    def _on_profile_double_click(self, item: QListWidgetItem) -> None:
        """Ouvre un onglet de session EPP pour le profil double-cliqué."""
        profile_data = item.data(Qt.ItemDataRole.UserRole)
        if not profile_data:
            return

        name = profile_data.get("name", "?")

        # Vérifie si un onglet pour ce profil est déjà ouvert
        for i in range(self._tab_widget.count()):
            if self._tab_widget.tabText(i) == name:
                self._tab_widget.setCurrentIndex(i)
                return

        # Charge les données complètes du profil depuis la DB
        profile_full = self._load_profile_data(profile_data.get("id"))
        if profile_full is None:
            self.log_to_console(f"Profil '{name}' introuvable en base.", COLOR_ERROR)
            return

        # Crée l'onglet de session
        from src.ui.session_tab import SessionTab
        tab = SessionTab(profile=profile_full, parent=self)
        tab.log_message.connect(self.log_to_console)

        idx = self._tab_widget.addTab(tab, name)
        self._tab_widget.setCurrentIndex(idx)
        self.log_to_console(f"Session ouverte pour : {name}", COLOR_INFO)

    def _load_profile_data(self, profile_id: int) -> dict | None:
        """Charge les données complètes d'un profil depuis la base de données."""
        if profile_id is None:
            return None
        try:
            from src.db.database import get_session
            from src.db.models import EppProfile
            session = get_session()
            profile = session.get(EppProfile, profile_id)
            if profile is None:
                session.close()
                return None
            data = {
                "id": profile.id,
                "name": profile.name,
                "host": profile.host,
                "port": profile.port,
                "login": profile.login,
                "password_encrypted": profile.password_encrypted,
                "tls_cert_path": profile.tls_cert_path,
                "tls_key_path": profile.tls_key_path,
                "environment": profile.environment,
                "role": getattr(profile, "role", "registrar") or "registrar",
                "tags": profile.tags,
                "timeout": getattr(profile, "timeout", 30) or 30,
                "keepalive_interval": getattr(profile, "keepalive_interval", 60) or 60,
            }
            session.close()
            return data
        except Exception as exc:
            logger.warning("Erreur de chargement du profil %s : %s", profile_id, exc)
            return None

    def _on_tab_close(self, index: int) -> None:
        """Ferme l'onglet demandé (sauf l'onglet Bienvenue index=0)."""
        if index == 0:
            return
        self._tab_widget.removeTab(index)

    def _on_profile_context_menu(self, pos) -> None:
        """Affiche le menu contextuel clic-droit sur la liste des profils."""
        item = self._profile_list.itemAt(pos)
        if item is None:
            return

        menu = QMenu(self)
        act_open = menu.addAction("Ouvrir une session")
        menu.addSeparator()
        act_edit = menu.addAction("Modifier le profil…")
        act_delete = menu.addAction("Supprimer le profil")

        act_open.triggered.connect(lambda: self._on_profile_double_click(item))
        act_edit.triggered.connect(lambda: self._on_edit_profile(item))
        act_delete.triggered.connect(lambda: self._on_delete_profile(item))

        menu.exec(self._profile_list.mapToGlobal(pos))

    def _on_edit_profile(self, item: QListWidgetItem) -> None:
        """Ouvre le dialogue d'édition du profil sélectionné."""
        profile_data = item.data(Qt.ItemDataRole.UserRole)
        if not profile_data:
            return
        from src.ui.profile_dialog import ProfileDialog
        dialog = ProfileDialog(parent=self, profile_id=profile_data.get("id"))
        if dialog.exec():
            self.log_to_console("Profil modifié.", COLOR_SUCCESS)
            self._refresh_profiles_from_db()

    def _on_delete_profile(self, item: QListWidgetItem) -> None:
        """Supprime le profil après confirmation."""
        profile_data = item.data(Qt.ItemDataRole.UserRole)
        if not profile_data:
            return
        name = profile_data.get("name", "?")
        reply = QMessageBox.question(
            self,
            "Supprimer le profil",
            f"Supprimer le profil « {name} » ?\n"
            "Cette action est irréversible.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            from src.db.database import get_session
            from src.db.models import EppProfile
            session = get_session()
            profile = session.get(EppProfile, profile_data.get("id"))
            if profile:
                session.delete(profile)
                session.commit()
            session.close()
            self.log_to_console(f"Profil '{name}' supprimé.", COLOR_INFO)
            self._refresh_profiles_from_db()
        except Exception as exc:
            self.log_to_console(f"Erreur suppression : {exc}", COLOR_ERROR)

    def _refresh_profiles_from_db(self) -> None:
        """Recharge la liste des profils depuis la base de données."""
        try:
            from src.db.database import get_session
            from src.db.models import EppProfile
            session = get_session()
            profiles = session.query(EppProfile).all()
            profile_dicts = [
                {"name": p.name, "connected": False, "id": p.id}
                for p in profiles
            ]
            session.close()
            self.refresh_profile_list(profile_dicts)
        except RuntimeError:
            # DB non initialisée — normal au premier lancement
            pass
