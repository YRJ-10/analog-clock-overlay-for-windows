import sys
import os
import ctypes
import winreg
import json
import winsound
from PySide6.QtCore import Qt, QTimer, QTime, QDate, QLocale, QDateTime, QRect
from PySide6.QtWidgets import (
    QApplication, QWidget, QSystemTrayIcon, QMenu, QDialog,
    QVBoxLayout, QHBoxLayout, QLabel, QTimeEdit, QSpinBox, QPushButton, QLineEdit
)
from PySide6.QtGui import (
    QPainter, QColor, QPen, QIcon, QPixmap, QFont, QCursor,
    QRegion, QPainterPath, QBrush, QFontMetrics
)


# ---------------------------------------------------------------------------
# Resource & Persistence Helpers
# ---------------------------------------------------------------------------

def get_resource_path(relative_path):
    """Memastikan path aset benar saat dijalankan sebagai script maupun EXE."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


def get_notes_path():
    if hasattr(sys, '_MEIPASS'):
        base_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "notes.json")


def load_notes_data():
    path = get_notes_path()
    default_data = {"show_notes": True, "notes": []}
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    notes = data.get("notes", [])
                    return {
                        "show_notes": bool(data.get("show_notes", True)),
                        "notes": notes if isinstance(notes, list) else []
                    }
                if isinstance(data, list):
                    return {"show_notes": True, "notes": data}
        except Exception:
            return default_data
    return default_data


def save_notes_data(data):
    path = get_notes_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Ultra-lightweight Native Win32 Audio (Zero QtMultimedia / Zero FFmpeg)
# ---------------------------------------------------------------------------

if os.name == 'nt':
    _mci_send = ctypes.windll.winmm.mciSendStringW
    _mci_send.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
    _mci_send.restype = ctypes.c_uint
else:
    _mci_send = None


def play_audio_async(alias, file_path):
    """Putar MP3/WAV secara non-blocking lewat Win32 MCI tanpa QtMultimedia."""
    if not _mci_send or not os.path.exists(file_path):
        return False
    try:
        _mci_send(f"close {alias}", None, 0, None)
        err = _mci_send(f'open "{file_path}" type mpegvideo alias {alias}', None, 0, None)
        if err != 0:
            err = _mci_send(f'open "{file_path}" alias {alias}', None, 0, None)
        if err == 0:
            return _mci_send(f"play {alias} from 0", None, 0, None) == 0
    except Exception:
        pass
    return False


def close_all_audio():
    if _mci_send:
        for alias in ("chime", "alarm"):
            try:
                _mci_send(f"close {alias}", None, 0, None)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Pure Vector Icon Paths (Zero QtSvg / Zero XML Parsing)
# ---------------------------------------------------------------------------

def _build_bell_path():
    """Material Bell icon dalam koordinat viewBox 24x24."""
    path = QPainterPath()
    # Clapper
    path.moveTo(12.0, 22.0)
    path.cubicTo(13.1, 22.0, 14.0, 21.1, 14.0, 20.0)
    path.lineTo(10.0, 20.0)
    path.cubicTo(10.0, 21.1, 10.89, 22.0, 12.0, 22.0)
    path.closeSubpath()
    # Bell body
    path.moveTo(18.0, 16.0)
    path.lineTo(18.0, 11.0)
    path.cubicTo(18.0, 7.93, 16.36, 5.36, 13.5, 4.68)
    path.lineTo(13.5, 4.0)
    path.cubicTo(13.5, 3.17, 12.83, 2.5, 12.0, 2.5)
    path.cubicTo(11.17, 2.5, 10.5, 3.17, 10.5, 4.0)
    path.lineTo(10.5, 4.68)
    path.cubicTo(7.63, 5.36, 6.0, 7.92, 6.0, 11.0)
    path.lineTo(6.0, 16.0)
    path.lineTo(4.0, 18.0)
    path.lineTo(4.0, 19.0)
    path.lineTo(20.0, 19.0)
    path.lineTo(20.0, 18.0)
    path.lineTo(18.0, 16.0)
    path.closeSubpath()
    return path


def _build_hourglass_path():
    """Material Hourglass icon dalam koordinat viewBox 24x24."""
    path = QPainterPath()
    path.setFillRule(Qt.OddEvenFill)
    # Outer silhouette
    path.moveTo(6.0, 2.0)
    path.lineTo(6.0, 8.0)
    path.lineTo(10.0, 12.0)
    path.lineTo(6.0, 16.0)
    path.lineTo(6.0, 22.0)
    path.lineTo(18.0, 22.0)
    path.lineTo(18.0, 16.0)
    path.lineTo(14.0, 12.0)
    path.lineTo(18.0, 8.0)
    path.lineTo(18.0, 2.0)
    path.closeSubpath()
    # Bottom inner cutout
    path.moveTo(16.0, 16.5)
    path.lineTo(16.0, 20.0)
    path.lineTo(8.0, 20.0)
    path.lineTo(8.0, 16.5)
    path.lineTo(12.0, 12.5)
    path.closeSubpath()
    # Top inner cutout
    path.moveTo(12.0, 11.5)
    path.lineTo(8.0, 7.5)
    path.lineTo(8.0, 4.0)
    path.lineTo(16.0, 4.0)
    path.lineTo(16.0, 7.5)
    path.closeSubpath()
    return path


BELL_PATH = _build_bell_path()
HOURGLASS_PATH = _build_hourglass_path()


# ---------------------------------------------------------------------------
# Priority Notes Overlay (Lazy-initialized when enabled)
# ---------------------------------------------------------------------------

class NotesClickOverlay(QWidget):
    """
    Companion window interaktif untuk floating notes.
    Hanya menerima klik kiri 2x (double click) pada:
    - Tombol [+] -> buka dialog tambah catatan
    - Tombol [<] / [>] (saat > 1 halaman) -> pindah halaman catatan
    - Checkbox [ ] -> hapus catatan (selesai/done)
    - Teks catatan -> buka dialog detail/edit teks lengkap
    Area kosong kontainer tetap 100% tembus klik via QRegion mask.
    """
    def __init__(self, notes_overlay):
        super().__init__()
        self.notes_overlay = notes_overlay
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))

    def _prev_rect(self):
        return QRect(self.width() - 86, 2, 18, 22)

    def _next_rect(self):
        return QRect(self.width() - 46, 2, 18, 22)

    def _plus_rect(self):
        return QRect(self.width() - 26, 2, 24, 22)

    def update_geometry(self):
        if not self.notes_overlay.visible_enabled or not self.notes_overlay.isVisible():
            self.hide()
            return
        self.setGeometry(self.notes_overlay.geometry())

        mask = QRegion()
        # Area tombol [+]
        mask = mask.united(QRegion(self._plus_rect()))

        # Area tombol [<] dan [>] hanya aktif jika catatan > 1 halaman
        if self.notes_overlay.total_pages() > 1:
            mask = mask.united(QRegion(self._prev_rect()))
            mask = mask.united(QRegion(self._next_rect()))

        page_items = self.notes_overlay.get_page_items()
        if not page_items:
            mask = mask.united(QRegion(QRect(8, 26, self.width() - 16, 20)))
        else:
            for i in range(len(page_items)):
                row_y = 25 + i * 22
                mask = mask.united(QRegion(QRect(6, row_y + 2, 22, 18)))
                mask = mask.united(QRegion(QRect(28, row_y, self.width() - 34, 20)))

        self.setMask(mask)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.position()
            pt = pos.toPoint()
            x, y = pos.x(), pos.y()

            # 1. Tombol [+] atau area kosong saat belum ada catatan
            if self._plus_rect().contains(pt) or (not self.notes_overlay.notes and y > 24):
                self.open_add_dialog()
                event.accept()
                return

            # 2. Tombol navigasi halaman [<] dan [>] (wajib double-click)
            if self.notes_overlay.total_pages() > 1:
                if self._prev_rect().contains(pt):
                    self.notes_overlay.prev_page()
                    event.accept()
                    return
                if self._next_rect().contains(pt):
                    self.notes_overlay.next_page()
                    event.accept()
                    return

            # 3. Baris catatan pada halaman aktif
            if y > 24:
                row_idx = int((y - 25) // 22)
                page_items = self.notes_overlay.get_page_items()
                if 0 <= row_idx < len(page_items):
                    real_idx = self.notes_overlay.page_start_index() + row_idx
                    if x <= 28:
                        self.notes_overlay.notes.pop(real_idx)
                        self.notes_overlay.save()
                        self.notes_overlay.clamp_page()
                        self.notes_overlay.update_geometry()
                        self.notes_overlay.update()
                        event.accept()
                        return
                    self.open_detail_dialog(real_idx)
                    event.accept()
                    return

        super().mouseDoubleClickEvent(event)

    def open_add_dialog(self):
        dialog = QDialog(self.notes_overlay.clock)
        dialog.setWindowTitle("Tambah Catatan Prioritas")
        dialog.setFixedWidth(320)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Tulis Catatan Prioritas:"))
        line_edit = QLineEdit()
        line_edit.setPlaceholderText("Ketik catatan lalu Enter...")
        layout.addWidget(line_edit)

        btn_layout = QHBoxLayout()
        btn_ok = QPushButton("Tambah")
        btn_cancel = QPushButton("Batal")
        btn_layout.addWidget(btn_ok)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

        def on_ok():
            text = line_edit.text().strip()
            if text:
                self.notes_overlay.notes.append(text)
                self.notes_overlay.save()
                # Langsung pindah ke halaman terakhir agar catatan baru langsung terlihat
                self.notes_overlay.current_page = self.notes_overlay.total_pages() - 1
                self.notes_overlay.update_geometry()
                self.notes_overlay.update()
            dialog.accept()

        btn_ok.clicked.connect(on_ok)
        line_edit.returnPressed.connect(on_ok)
        btn_cancel.clicked.connect(dialog.reject)
        line_edit.setFocus()
        dialog.exec()

    def open_detail_dialog(self, item_idx):
        if not (0 <= item_idx < len(self.notes_overlay.notes)):
            return
        current_text = self.notes_overlay.notes[item_idx]

        dialog = QDialog(self.notes_overlay.clock)
        dialog.setWindowTitle("Detail Catatan Prioritas")
        dialog.setFixedWidth(340)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Isi Lengkap Catatan:"))

        line_edit = QLineEdit(current_text)
        layout.addWidget(line_edit)

        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Simpan")
        btn_delete = QPushButton("Hapus")
        btn_close = QPushButton("Tutup")
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_delete)
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)

        def on_save():
            new_text = line_edit.text().strip()
            if new_text:
                self.notes_overlay.notes[item_idx] = new_text
                self.notes_overlay.save()
                self.notes_overlay.update_geometry()
                self.notes_overlay.update()
            dialog.accept()

        def on_delete():
            self.notes_overlay.notes.pop(item_idx)
            self.notes_overlay.save()
            self.notes_overlay.clamp_page()
            self.notes_overlay.update_geometry()
            self.notes_overlay.update()
            dialog.accept()

        btn_save.clicked.connect(on_save)
        line_edit.returnPressed.connect(on_save)
        btn_delete.clicked.connect(on_delete)
        btn_close.clicked.connect(dialog.reject)
        line_edit.setFocus()
        dialog.exec()


class NotesOverlay(QWidget):
    """
    Jendela visual untuk floating notes / priority todo list.
    100% transparan & ghost (WS_EX_TRANSPARENT) dengan teks outlined (hitam-putih)
    dan pagination otomatis agar tidak pernah terpotong batas bawah layar.
    """
    def __init__(self, clock, initial_data=None):
        super().__init__()
        self.clock = clock
        data = initial_data if initial_data is not None else load_notes_data()
        self.notes = data["notes"]
        self.visible_enabled = data["show_notes"]
        self.max_items_per_page = 10
        self.items_per_page = 10
        self.current_page = 0
        self._target_opacity = 0.65

        # Cached drawing resources
        self._header_font = QFont("Segoe UI", 8, QFont.Bold)
        self._page_font = QFont("Segoe UI", 7, QFont.Bold)
        self._nav_font = QFont("Segoe UI", 9, QFont.Bold)
        self._plus_font = QFont("Segoe UI", 12, QFont.Bold)
        self._item_font = QFont("Segoe UI", 8, QFont.DemiBold)
        self._stroke_color = QColor(0, 0, 0, 235)
        self._white_brush = QBrush(QColor(255, 255, 255))
        self._dim_brush = QBrush(QColor(165, 165, 175))
        self._empty_brush = QBrush(QColor(235, 235, 240))
        self._pen_chk_outer = QPen(self._stroke_color, 3.0)
        self._pen_chk_inner = QPen(QColor(255, 255, 255), 1.3)
        self._pen_stroke_header = QPen(self._stroke_color, 2.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        self._pen_stroke_plus = QPen(self._stroke_color, 3.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        self._pen_stroke_empty = QPen(self._stroke_color, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setWindowOpacity(0.65)

        self.click_overlay = NotesClickOverlay(self)

    def _compute_items_per_page(self, top_y):
        screen = QApplication.primaryScreen().availableGeometry()
        avail_h = max(60, (screen.y() + screen.height()) - top_y - 10)
        max_rows_on_screen = max(1, (avail_h - 32) // 22)
        return min(self.max_items_per_page, max_rows_on_screen)

    def total_pages(self):
        if not self.notes:
            return 1
        return (len(self.notes) + self.items_per_page - 1) // self.items_per_page

    def clamp_page(self):
        tp = self.total_pages()
        if self.current_page >= tp:
            self.current_page = tp - 1
        if self.current_page < 0:
            self.current_page = 0

    def page_start_index(self):
        self.clamp_page()
        return self.current_page * self.items_per_page

    def get_page_items(self):
        start = self.page_start_index()
        return self.notes[start:start + self.items_per_page]

    def prev_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self.update_geometry()
            self.update()

    def next_page(self):
        if self.current_page < self.total_pages() - 1:
            self.current_page += 1
            self.update_geometry()
            self.update()

    def save(self):
        save_notes_data({"show_notes": self.visible_enabled, "notes": self.notes})

    def set_visible_enabled(self, enabled):
        self.visible_enabled = enabled
        self.save()

    def update_geometry(self):
        if not self.visible_enabled:
            self.hide()
            self.click_overlay.hide()
            return

        w = max(160, self.clock.width())
        x = int(self.clock.x() + (self.clock.width() - w) / 2.0)
        y = int(self.clock.y() + self.clock.height() + 6)

        self.items_per_page = self._compute_items_per_page(y)
        self.clamp_page()
        page_items = self.get_page_items()
        content_rows = max(1, len(page_items))
        h = 24 + (content_rows * 22) + 8

        self.setGeometry(x, y, w, h)
        if self.clock.isVisible():
            self.show()
            self.click_overlay.update_geometry()
            self.click_overlay.show()
        self.update()

    def get_target_opacity(self, mouse_pos):
        return 0.25 if self.geometry().contains(mouse_pos) else 0.65

    def step_opacity(self, mouse_pos):
        """Geser opacity 1 langkah menuju target. Return True jika masih butuh animasi."""
        if not self.isVisible():
            return False
        target = self.get_target_opacity(mouse_pos)
        curr = self.windowOpacity()
        diff = target - curr
        if abs(diff) <= 0.005:
            return False
        if abs(diff) > 0.04:
            self.setWindowOpacity(curr + (0.06 if diff > 0 else -0.06))
            return True
        self.setWindowOpacity(target)
        return False

    def _draw_stroked_text(self, p, x, top, height, font, text, stroke_pen, fill_brush):
        fm = QFontMetrics(font)
        baseline_y = top + (height + fm.ascent() - fm.descent()) / 2.0
        path = QPainterPath()
        path.addText(x, baseline_y, font, text)
        p.strokePath(path, stroke_pen)
        p.fillPath(path, fill_brush)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        # Header: PRIORITAS
        self._draw_stroked_text(p, 8, 4, 18, self._header_font, "PRIORITAS", self._pen_stroke_header, self._white_brush)

        # Navigasi halaman < 1/2 > (hanya muncul jika > 1 halaman)
        tp = self.total_pages()
        if tp > 1:
            fm_nav = QFontMetrics(self._nav_font)
            prev_brush = self._white_brush if self.current_page > 0 else self._dim_brush
            next_brush = self._white_brush if self.current_page < tp - 1 else self._dim_brush

            prev_x = self.width() - 86 + (18 - fm_nav.horizontalAdvance("<")) / 2.0
            self._draw_stroked_text(p, prev_x, 3, 20, self._nav_font, "<", self._pen_stroke_header, prev_brush)

            page_str = f"{self.current_page + 1}/{tp}"
            fm_page = QFontMetrics(self._page_font)
            page_x = self.width() - 68 + (22 - fm_page.horizontalAdvance(page_str)) / 2.0
            self._draw_stroked_text(p, page_x, 4, 18, self._page_font, page_str, self._pen_stroke_empty, self._white_brush)

            next_x = self.width() - 46 + (18 - fm_nav.horizontalAdvance(">")) / 2.0
            self._draw_stroked_text(p, next_x, 3, 20, self._nav_font, ">", self._pen_stroke_header, next_brush)

        # Tombol [+]
        fm_plus = QFontMetrics(self._plus_font)
        plus_x = self.width() - 26 + (24 - fm_plus.horizontalAdvance("+")) / 2.0
        self._draw_stroked_text(p, plus_x, 2, 20, self._plus_font, "+", self._pen_stroke_plus, self._white_brush)

        # Items untuk halaman aktif
        page_items = self.get_page_items()
        if not page_items:
            self._draw_stroked_text(
                p, 10, 26, 22, self._item_font, "Klik 2x [+] untuk tambah",
                self._pen_stroke_empty, self._empty_brush
            )
        else:
            fm_item = QFontMetrics(self._item_font)
            available_w = self.width() - 32
            for i, note in enumerate(page_items):
                row_y = 25 + i * 22
                p.setBrush(Qt.NoBrush)
                p.setPen(self._pen_chk_outer)
                p.drawRoundedRect(10, row_y + 4, 12, 12, 3, 3)
                p.setPen(self._pen_chk_inner)
                p.drawRoundedRect(10, row_y + 4, 12, 12, 3, 3)

                elided = fm_item.elidedText(note, Qt.ElideRight, available_w)
                self._draw_stroked_text(p, 28, row_y, 20, self._item_font, elided, self._pen_stroke_header, self._white_brush)


# ---------------------------------------------------------------------------
# Interactive Icon Overlay (Alarm & Timer)
# ---------------------------------------------------------------------------

class IconOverlay(QWidget):
    """
    Jendela interaktif mini transparan yang menempel persis di atas ikon Timer & Alarm.
    Double-click kiri membuka dialog, klik kanan menghapus/membatalkan.
    """
    def __init__(self, clock):
        super().__init__()
        self.clock = clock
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))

    def update_geometry(self):
        cx = self.clock.width() / 2.0
        cy = self.clock.height() / 2.0
        scale = min(self.clock.width(), self.clock.height()) / 200.0
        w = max(1, int(52 * scale))
        h = max(1, int(42 * scale))
        left = int(self.clock.x() + cx - (w / 2.0))
        top = int(self.clock.y() + cy - (56 * scale))
        self.setGeometry(left, top, w, h)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            if event.position().x() < self.width() / 2.0:
                self.clock.open_alarm_dialog()
            else:
                self.clock.open_timer_dialog()
            event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            if event.position().x() < self.width() / 2.0:
                self.clock.alarm_time = None
            else:
                self.clock.timer_end_time = None
            self.clock.update()
            event.accept()


# ---------------------------------------------------------------------------
# Main Analog Clock Overlay (Static Face Cache + Event-Driven Timers)
# ---------------------------------------------------------------------------

class AnalogClock(QWidget):
    def __init__(self):
        super().__init__()
        self.edit_mode = False
        self.color = QColor("white")
        self.base_opacity = 1.0
        self.glow_factor = 0
        self.last_hour = QTime.currentTime().hour()

        self.alarm_time = None
        self.last_alarm_triggered = None
        self.timer_end_time = None
        self.timer_1m_warned = False
        self._topmost_tick = 0

        # Cached drawing objects (allocated once)
        self._locale_id = QLocale("id")
        self._shadow_color = QColor(0, 0, 0, 100)
        self._font_day = QFont("Segoe UI", 14, QFont.Bold)
        self._font_date = QFont("Segoe UI", 8, QFont.DemiBold)
        self._font_badge = QFont("Segoe UI", 7, QFont.DemiBold)
        self._font_num = QFont("Segoe UI", 16, QFont.Bold)
        self._face_cache = None
        self._face_cache_key = None

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.current_width = 160
        self.current_height = 160
        self.update_geometry()

        # Companion overlays (NotesOverlay lazy-initialized if disabled at startup)
        self.icon_overlay = IconOverlay(self)
        self._notes_data = load_notes_data()
        self.notes_overlay = NotesOverlay(self, self._notes_data) if self._notes_data["show_notes"] else None

        self.set_click_through(True)
        self.force_topmost()

        # 1. Clock & schedule timer: 1 wake-up per second (aligned to exact second)
        self.clock_timer = QTimer(self)
        self.clock_timer.setSingleShot(True)
        self.clock_timer.timeout.connect(self.on_second_tick)
        self._schedule_next_second()

        # 2. Lightweight hover check (120ms, zero repainting unless entering/leaving)
        self.hover_timer = QTimer(self)
        self.hover_timer.timeout.connect(self.on_hover_check)
        self.hover_timer.start(120)

        # 3. On-demand animation timer (33ms, STOPPED 99.9% of the time)
        self.anim_timer = QTimer(self)
        self.anim_timer.setInterval(33)
        self.anim_timer.timeout.connect(self.on_anim_tick)

    def ensure_notes_overlay(self):
        if self.notes_overlay is None:
            self.notes_overlay = NotesOverlay(self, self._notes_data)
        return self.notes_overlay

    def is_notes_enabled(self):
        if self.notes_overlay is not None:
            return self.notes_overlay.visible_enabled
        return self._notes_data["show_notes"]

    def _schedule_next_second(self):
        msec = QTime.currentTime().msec()
        delay = max(50, 1000 - msec + 15)
        self.clock_timer.start(delay)

    # --- Audio Playback ---

    def play_beeps(self):
        audio_path = get_resource_path(os.path.join("audio", "alarm.wav"))
        if not play_audio_async("alarm", audio_path):
            self.beep_count = 0
            def do_beep():
                try:
                    winsound.Beep(1000, 200)
                except Exception:
                    pass
                self.beep_count += 1
                if self.beep_count < 4:
                    QTimer.singleShot(400, do_beep)
            do_beep()

    def play_voice_warning(self):
        audio_path = get_resource_path(os.path.join("audio", "tersisa_1_menit.mp3"))
        play_audio_async("alarm", audio_path)

    def trigger_chime(self):
        self.glow_factor = 100
        if not self.anim_timer.isActive():
            self.anim_timer.start()
        current_hour = QTime.currentTime().hour()
        audio_path = get_resource_path(os.path.join("audio", f"jam_{current_hour}.mp3"))
        if not play_audio_async("chime", audio_path):
            try:
                winsound.Beep(1000, 200)
            except Exception:
                pass

    # --- Dialogs ---

    def open_alarm_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Set Alarm")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Atur Waktu Alarm:"))
        time_edit = QTimeEdit()
        time_edit.setTime(self.alarm_time if self.alarm_time else QTime.currentTime().addSecs(3600))
        layout.addWidget(time_edit)

        btn_layout = QHBoxLayout()
        btn_ok = QPushButton("OK")
        btn_clear = QPushButton("Hapus")
        btn_cancel = QPushButton("Batal")
        btn_layout.addWidget(btn_ok)
        btn_layout.addWidget(btn_clear)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

        def on_ok():
            self.alarm_time = time_edit.time()
            self.last_alarm_triggered = None
            self.update()
            dialog.accept()

        def on_clear():
            self.alarm_time = None
            self.update()
            dialog.accept()

        btn_ok.clicked.connect(on_ok)
        btn_clear.clicked.connect(on_clear)
        btn_cancel.clicked.connect(dialog.reject)
        dialog.exec()

    def open_timer_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Set Timer")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Atur Durasi Timer (menit):"))
        spin_box = QSpinBox()
        spin_box.setRange(1, 1440)
        spin_box.setValue(5)
        layout.addWidget(spin_box)

        btn_layout = QHBoxLayout()
        btn_ok = QPushButton("OK")
        btn_clear = QPushButton("Hapus")
        btn_cancel = QPushButton("Batal")
        btn_layout.addWidget(btn_ok)
        btn_layout.addWidget(btn_clear)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

        def on_ok():
            self.timer_end_time = QDateTime.currentDateTime().addSecs(spin_box.value() * 60)
            self.timer_1m_warned = False
            self.update()
            dialog.accept()

        def on_clear():
            self.timer_end_time = None
            self.update()
            dialog.accept()

        btn_ok.clicked.connect(on_ok)
        btn_clear.clicked.connect(on_clear)
        btn_cancel.clicked.connect(dialog.reject)
        dialog.exec()

    # --- Timers (Ultra-Low Idle CPU) ---

    def on_second_tick(self):
        self._schedule_next_second()
        current_time = QTime.currentTime()

        # Hourly chime
        if current_time.hour() != self.last_hour and current_time.minute() == 0:
            self.trigger_chime()
            self.last_hour = current_time.hour()

        # Timer check
        if self.timer_end_time:
            rem = QDateTime.currentDateTime().msecsTo(self.timer_end_time)
            if rem <= 0:
                self.timer_end_time = None
                self.play_beeps()
            elif rem <= 60000 and not self.timer_1m_warned:
                self.timer_1m_warned = True
                self.play_voice_warning()

        # Alarm check
        if self.alarm_time:
            alarm_key = f"{self.alarm_time.hour()}:{self.alarm_time.minute()}"
            now_key = f"{current_time.hour()}:{current_time.minute()}"
            if now_key == alarm_key and self.last_alarm_triggered != alarm_key:
                self.last_alarm_triggered = alarm_key
                self.play_beeps()
                self.alarm_time = None

        self.update()

        # Force topmost every 5 seconds instead of every 1 second
        self._topmost_tick += 1
        if self._topmost_tick >= 5:
            self._topmost_tick = 0
            self.force_topmost()

    def on_hover_check(self):
        if self.anim_timer.isActive():
            return
        mouse_pos = QCursor.pos()
        target_clock = 0.05 if self.geometry().contains(mouse_pos) else self.base_opacity
        need_anim = abs(self.windowOpacity() - target_clock) > 0.005

        if not need_anim and self.notes_overlay and self.notes_overlay.isVisible():
            target_notes = self.notes_overlay.get_target_opacity(mouse_pos)
            if abs(self.notes_overlay.windowOpacity() - target_notes) > 0.005:
                need_anim = True

        if need_anim or self.glow_factor > 0:
            self.anim_timer.start()

    def on_anim_tick(self):
        mouse_pos = QCursor.pos()
        still_running = False

        # Smoothly transition clock opacity (only call setWindowOpacity when changing)
        target = 0.05 if self.geometry().contains(mouse_pos) else self.base_opacity
        curr = self.windowOpacity()
        diff = target - curr
        if abs(diff) > 0.005:
            if abs(diff) > 0.04:
                self.setWindowOpacity(curr + (0.08 if diff > 0 else -0.08))
                still_running = True
            else:
                self.setWindowOpacity(target)

        # Smoothly transition notes opacity
        if self.notes_overlay and self.notes_overlay.isVisible():
            if self.notes_overlay.step_opacity(mouse_pos):
                still_running = True

        # Fade out hourly chime glow
        if self.glow_factor > 0:
            self.glow_factor = max(0, self.glow_factor - 4)
            self.update()
            if self.glow_factor > 0:
                still_running = True

        if not still_running:
            self.anim_timer.stop()

    # --- Geometry & Window State ---

    def update_geometry(self):
        screen = QApplication.primaryScreen().availableGeometry()
        x = screen.width() - self.current_width
        y = 0
        self.setGeometry(x, y, self.current_width, self.current_height)
        self._face_cache_key = None
        if hasattr(self, 'icon_overlay'):
            self.icon_overlay.update_geometry()
        if hasattr(self, 'notes_overlay') and self.notes_overlay:
            self.notes_overlay.update_geometry()

    def force_topmost(self):
        if os.name == 'nt':
            HWND_TOPMOST = -1
            FLAGS = 0x0001 | 0x0002 | 0x0010 | 0x0040  # NOSIZE | NOMOVE | NOACTIVATE | SHOWWINDOW
            set_pos = ctypes.windll.user32.SetWindowPos
            set_pos(self.winId(), HWND_TOPMOST, 0, 0, 0, 0, FLAGS)
            if hasattr(self, 'icon_overlay'):
                set_pos(self.icon_overlay.winId(), HWND_TOPMOST, 0, 0, 0, 0, FLAGS)
            if hasattr(self, 'notes_overlay') and self.notes_overlay and self.notes_overlay.visible_enabled and self.notes_overlay.isVisible():
                set_pos(self.notes_overlay.winId(), HWND_TOPMOST, 0, 0, 0, 0, FLAGS)
                set_pos(self.notes_overlay.click_overlay.winId(), HWND_TOPMOST, 0, 0, 0, 0, FLAGS)
        else:
            self.raise_()
            if hasattr(self, 'icon_overlay'):
                self.icon_overlay.raise_()
            if hasattr(self, 'notes_overlay') and self.notes_overlay and self.notes_overlay.visible_enabled:
                self.notes_overlay.raise_()
                self.notes_overlay.click_overlay.raise_()

    def refresh_overlay(self):
        self.set_click_through(not self.edit_mode)

        if self.isMinimized():
            self.showNormal()
            self.icon_overlay.showNormal()
            if self.notes_overlay and self.notes_overlay.visible_enabled:
                self.notes_overlay.showNormal()
                self.notes_overlay.click_overlay.showNormal()
        else:
            self.show()
            self.icon_overlay.show()
            if self.notes_overlay and self.notes_overlay.visible_enabled:
                self.notes_overlay.show()
                self.notes_overlay.click_overlay.show()

        self.force_topmost()
        self.raise_()
        self.update()
        self.icon_overlay.update_geometry()
        self.icon_overlay.raise_()
        if self.notes_overlay and self.notes_overlay.visible_enabled:
            self.notes_overlay.update_geometry()
            self.notes_overlay.raise_()
            self.notes_overlay.click_overlay.raise_()

    def set_click_through(self, enabled):
        self.setWindowFlag(Qt.WindowTransparentForInput, enabled)
        self.show()

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, 'icon_overlay'):
            self.icon_overlay.update_geometry()
            self.icon_overlay.show()
        if hasattr(self, 'notes_overlay') and self.notes_overlay and self.notes_overlay.visible_enabled:
            self.notes_overlay.update_geometry()
            self.notes_overlay.show()
            self.notes_overlay.click_overlay.show()

    def hideEvent(self, event):
        super().hideEvent(event)
        if hasattr(self, 'icon_overlay'):
            self.icon_overlay.hide()
        if hasattr(self, 'notes_overlay') and self.notes_overlay:
            self.notes_overlay.hide()
            self.notes_overlay.click_overlay.hide()

    def closeEvent(self, event):
        close_all_audio()
        if hasattr(self, 'icon_overlay'):
            self.icon_overlay.close()
        if hasattr(self, 'notes_overlay') and self.notes_overlay:
            self.notes_overlay.close()
            self.notes_overlay.click_overlay.close()
        super().closeEvent(event)

    # --- Cached Static Face Rendering + Ultra-Fast Paint ---

    def _draw_vector_icon(self, p, path, x, y, size, color):
        p.save()
        p.translate(x, y)
        s = size / 24.0
        p.scale(s, s)
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawPath(path)
        p.restore()

    def _rebuild_face_cache(self, date):
        w, h = self.width(), self.height()
        dpr = self.devicePixelRatioF()
        pixmap = QPixmap(int(w * dpr), int(h * dpr))
        pixmap.setDevicePixelRatio(dpr)
        pixmap.fill(Qt.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        side = min(w, h)
        painter.translate(w / 2.0, h / 2.0)
        painter.scale(side / 200.0, side / 200.0)

        day_str = self._locale_id.toString(date, "dddd").capitalize()
        date_str = self._locale_id.toString(date, "d MMMM yyyy")

        for color, is_shadow in ((self._shadow_color, True), (self.color, False)):
            painter.save()
            if is_shadow:
                painter.translate(2, 2)

            # Outer circle
            pen = QPen(color)
            pen.setWidth(4)
            painter.setPen(pen)
            painter.drawEllipse(-90, -90, 180, 180)

            # Day & Date
            painter.setPen(color)
            painter.setFont(self._font_day)
            painter.drawText(-60, 4, 120, 24, Qt.AlignCenter, day_str)
            painter.setFont(self._font_date)
            painter.drawText(-60, 27, 120, 15, Qt.AlignCenter, date_str)

            # Alarm & Timer pure vector icons
            self._draw_vector_icon(painter, BELL_PATH, -22, -52, 20, color)
            self._draw_vector_icon(painter, HOURGLASS_PATH, 2, -52, 20, color)

            # Numbers 1..12
            painter.setPen(color)
            painter.setFont(self._font_num)
            for i in range(1, 13):
                painter.save()
                painter.rotate(30.0 * i)
                painter.translate(0, -68)
                painter.rotate(-30.0 * i)
                painter.drawText(-20, -20, 40, 40, Qt.AlignCenter, str(i))
                painter.restore()

            painter.restore()

        painter.end()
        self._face_cache = pixmap
        self._face_cache_key = (w, h, self.color.name(), date.toJulianDay())

    def paintEvent(self, event):
        date = QDate.currentDate()
        cache_key = (self.width(), self.height(), self.color.name(), date.toJulianDay())
        if self._face_cache is None or self._face_cache_key != cache_key:
            self._rebuild_face_cache(date)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())

        # 1. Glow ring (only active for ~1s per hour)
        if self.glow_factor > 0:
            painter.save()
            painter.translate(self.width() / 2.0, self.height() / 2.0)
            painter.scale(side / 200.0, side / 200.0)
            glow_color = QColor(self.color)
            glow_color.setAlpha(self.glow_factor)
            glow_pen = QPen(glow_color)
            glow_pen.setWidth(10)
            painter.setPen(glow_pen)
            painter.drawEllipse(-92, -92, 184, 184)
            painter.restore()

        # 2. Blit cached static clock face
        painter.drawPixmap(0, 0, self._face_cache)

        # 3. Draw dynamic elements only (hands + active alarm/timer text)
        now_dt = QDateTime.currentDateTime()
        time = now_dt.time()
        sec = time.second()
        minute = time.minute()
        hour = time.hour()

        alarm_str = self.alarm_time.toString("HH:mm") if self.alarm_time else None
        timer_str = None
        if self.timer_end_time:
            rem = now_dt.msecsTo(self.timer_end_time)
            if rem > 0:
                secs = rem // 1000
                timer_str = f"{secs // 60:02}:{secs % 60:02}"

        painter.translate(self.width() / 2.0, self.height() / 2.0)
        painter.scale(side / 200.0, side / 200.0)

        hour_angle = 30.0 * ((hour % 12) + minute / 60.0 + sec / 3600.0)
        minute_angle = 6.0 * (minute + sec / 60.0)
        second_angle = 6.0 * sec

        for color, is_shadow in ((self._shadow_color, True), (self.color, False)):
            painter.save()
            if is_shadow:
                painter.translate(2, 2)

            if alarm_str or timer_str:
                painter.setFont(self._font_badge)
                painter.setPen(color)
                if alarm_str:
                    painter.drawText(-32, -30, 40, 14, Qt.AlignCenter, alarm_str)
                if timer_str:
                    painter.drawText(-6, -30, 40, 14, Qt.AlignCenter, timer_str)

            pen = QPen(color)
            pen.setWidth(4)
            painter.setPen(pen)

            # Hour hand
            painter.save()
            painter.rotate(hour_angle)
            painter.drawLine(0, 0, 0, -40)
            painter.restore()

            # Minute hand
            painter.save()
            painter.rotate(minute_angle)
            painter.drawLine(0, 0, 0, -60)
            painter.restore()

            # Second hand (discrete tick-tock)
            pen.setWidth(1)
            painter.setPen(pen)
            painter.save()
            painter.rotate(second_angle)
            painter.drawLine(0, 0, 0, -75)
            painter.restore()

            painter.restore()

    # --- Edit Mode Drag ---

    def mousePressEvent(self, event):
        if self.edit_mode and event.button() == Qt.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.edit_mode and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_pos)
            self.icon_overlay.update_geometry()
            if self.notes_overlay:
                self.notes_overlay.update_geometry()
            event.accept()


# ---------------------------------------------------------------------------
# System Tray
# ---------------------------------------------------------------------------

def create_tray_icon(clock_widget, app):
    reg_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    app_name = "AnalogClockOverlay"

    def is_startup_enabled():
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_READ)
            winreg.QueryValueEx(key, app_name)
            winreg.CloseKey(key)
            return True
        except OSError:
            return False

    def toggle_startup(checked):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_WRITE)
            if checked:
                if getattr(sys, 'frozen', False):
                    path = sys.executable
                else:
                    path = f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}"'
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, path)
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        except Exception as e:
            print(f"Failed to set startup: {e}")

    icon_path = get_resource_path("icon.png")
    if os.path.exists(icon_path):
        tray_icon = QIcon(QPixmap(icon_path).scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    else:
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)
        p = QPainter(pixmap)
        p.setBrush(QColor("cyan"))
        p.drawEllipse(10, 10, 44, 44)
        p.end()
        tray_icon = QIcon(pixmap)

    tray = QSystemTrayIcon(tray_icon, app)
    menu = QMenu()

    menu.addAction("Refresh Clock").triggered.connect(clock_widget.refresh_overlay)

    def toggle_notes(checked):
        notes = clock_widget.ensure_notes_overlay()
        notes.set_visible_enabled(checked)
        if checked:
            notes.update_geometry()
            notes.show()
            notes.click_overlay.show()
            notes.raise_()
            notes.click_overlay.raise_()
        else:
            notes.hide()
            notes.click_overlay.hide()

    notes_action = menu.addAction("Show Priority Notes")
    notes_action.setCheckable(True)
    notes_action.setChecked(clock_widget.is_notes_enabled())
    notes_action.triggered.connect(toggle_notes)

    menu.addSeparator()

    def toggle_edit():
        clock_widget.edit_mode = not clock_widget.edit_mode
        clock_widget.set_click_through(not clock_widget.edit_mode)
        edit_action.setChecked(clock_widget.edit_mode)

    edit_action = menu.addAction("Edit Mode (Drag)")
    edit_action.setCheckable(True)
    edit_action.triggered.connect(toggle_edit)

    menu.addSeparator()

    color_menu = menu.addMenu("Theme Colors")
    def change_color(c):
        clock_widget.color = QColor(c)
        clock_widget._face_cache_key = None
        clock_widget.update()

    color_menu.addAction("Classic White").triggered.connect(lambda: change_color("white"))
    color_menu.addAction("Cyan Glow").triggered.connect(lambda: change_color("#00ffff"))
    color_menu.addAction("Luxury Gold").triggered.connect(lambda: change_color("#ffd700"))
    color_menu.addAction("Neon Pink").triggered.connect(lambda: change_color("#ff00ff"))
    color_menu.addAction("Emerald Green").triggered.connect(lambda: change_color("#50c878"))
    color_menu.addAction("Midnight Blue").triggered.connect(lambda: change_color("#191970"))

    scale_menu = menu.addMenu("Scale / Size")
    def change_scale(w, h):
        clock_widget.current_width = w
        clock_widget.current_height = h
        clock_widget.update_geometry()

    scale_menu.addAction("Tiny (100px)").triggered.connect(lambda: change_scale(100, 100))
    scale_menu.addAction("Small (160px)").triggered.connect(lambda: change_scale(160, 160))
    scale_menu.addAction("Medium (240px)").triggered.connect(lambda: change_scale(240, 240))
    scale_menu.addAction("Large (320px)").triggered.connect(lambda: change_scale(320, 320))

    opacity_menu = menu.addMenu("Base Opacity")
    def set_base_opacity(o):
        clock_widget.base_opacity = o
        clock_widget.setWindowOpacity(o)

    opacity_menu.addAction("100%").triggered.connect(lambda: set_base_opacity(1.0))
    opacity_menu.addAction("70%").triggered.connect(lambda: set_base_opacity(0.7))
    opacity_menu.addAction("40%").triggered.connect(lambda: set_base_opacity(0.4))

    menu.addSeparator()

    startup_action = menu.addAction("Run at Startup")
    startup_action.setCheckable(True)
    startup_action.setChecked(is_startup_enabled())
    startup_action.triggered.connect(toggle_startup)

    menu.addSeparator()
    menu.addAction("Exit").triggered.connect(app.quit)

    def show_menu_on_left_click(reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            menu.popup(QCursor.pos())

    tray.setContextMenu(menu)
    tray.activated.connect(show_menu_on_left_click)
    tray.show()
    return tray


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.aboutToQuit.connect(close_all_audio)
    clock = AnalogClock()
    tray = create_tray_icon(clock, app)
    sys.exit(app.exec())
