#!/usr/bin/python3
"""Interfaz pequeña para ratbagctl. No intercepta eventos de entrada."""
import re
import shutil
import subprocess
from pathlib import Path
from evdev import ecodes
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk

# Physical locations from Piper's diagram for USB 046d:4099 and 046d:c095.
BUTTON_MAP = {
    0: ('Clic izquierdo', 26, 44),
    9: ('Subir DPI', 26, 88),
    10: ('Bajar DPI', 26, 132),
    4: ('Botón del pulgar', 26, 176),
    5: ('Lateral delantero', 26, 220),
    3: ('Lateral trasero', 26, 264),
    1: ('Clic derecho', 465, 44),
    2: ('Clic de rueda', 465, 88),
    7: ('Rueda a la derecha', 465, 132),
    6: ('Rueda a la izquierda', 465, 176),
    8: ('Cambiar perfil', 465, 220),
}

def shortcut(key, *modifiers):
    if not modifiers:
        return ['key', key]
    return ['macro', *('+' + mod for mod in modifiers), key,
            *('-' + mod for mod in reversed(modifiers))]


CTRL = 'KEY_LEFTCTRL'
SHIFT = 'KEY_LEFTSHIFT'
ALT = 'KEY_LEFTALT'
SUPER = 'KEY_LEFTMETA'
CUSTOM_ACTION = 'combinacion-personalizada'
MODIFIERS = {
    CTRL: 'Ctrl', 'KEY_RIGHTCTRL': 'Ctrl derecho',
    SHIFT: 'Mayús', 'KEY_RIGHTSHIFT': 'Mayús derecho',
    ALT: 'Alt', 'KEY_RIGHTALT': 'AltGr',
    SUPER: 'Super', 'KEY_RIGHTMETA': 'Super derecho',
}

ACTIONS = {
    'Copiar (Ctrl+C)': shortcut('KEY_C', CTRL),
    'Pegar (Ctrl+V)': shortcut('KEY_V', CTRL),
    'Cortar (Ctrl+X)': shortcut('KEY_X', CTRL),
    'Deshacer (Ctrl+Z)': shortcut('KEY_Z', CTRL),
    'Rehacer (Ctrl+Mayús+Z)': shortcut('KEY_Z', CTRL, SHIFT),
    'Seleccionar todo (Ctrl+A)': shortcut('KEY_A', CTRL),
    'Buscar (Ctrl+F)': shortcut('KEY_F', CTRL),
    'Guardar (Ctrl+S)': shortcut('KEY_S', CTRL),
    'Guardar como (Ctrl+Mayús+S)': shortcut('KEY_S', CTRL, SHIFT),
    'Imprimir (Ctrl+P)': shortcut('KEY_P', CTRL),
    'Pestaña nueva (Ctrl+T)': shortcut('KEY_T', CTRL),
    'Cerrar pestaña (Ctrl+W)': shortcut('KEY_W', CTRL),
    'Reabrir pestaña (Ctrl+Mayús+T)': shortcut('KEY_T', CTRL, SHIFT),
    'Pestaña siguiente (Ctrl+Tab)': shortcut('KEY_TAB', CTRL),
    'Pestaña anterior (Ctrl+Mayús+Tab)': shortcut('KEY_TAB', CTRL, SHIFT),
    'Recargar página (Ctrl+R)': shortcut('KEY_R', CTRL),
    'Ir a la barra de direcciones (Ctrl+L)': shortcut('KEY_L', CTRL),
    'Navegar atrás (Alt+←)': shortcut('KEY_LEFT', ALT),
    'Navegar adelante (Alt+→)': shortcut('KEY_RIGHT', ALT),
    'Cambiar ventana (Alt+Tab)': shortcut('KEY_TAB', ALT),
    'Mostrar escritorio (Super+D)': shortcut('KEY_D', SUPER),
    'Bloquear pantalla (Super+L)': shortcut('KEY_L', SUPER),
    'Captura de pantalla (Impr Pant)': shortcut('KEY_SYSRQ'),
    'Capturar toda la pantalla (Mayús+Impr Pant)': shortcut('KEY_SYSRQ', SHIFT),
    'Capturar ventana activa (Alt+Impr Pant)': shortcut('KEY_SYSRQ', ALT),
    'Subir volumen': ['key', 'KEY_VOLUMEUP'],
    'Bajar volumen': ['key', 'KEY_VOLUMEDOWN'],
    'Silenciar': ['key', 'KEY_MUTE'],
    'Reproducir / pausa': ['key', 'KEY_PLAYPAUSE'],
    'Pista siguiente': ['key', 'KEY_NEXTSONG'],
    'Pista anterior': ['key', 'KEY_PREVIOUSSONG'],
    'Botón atrás': ['button', '8'],
    'Botón adelante': ['button', '9'],
}


def event_key(event):
    # GTK uses XKB keycodes on Ubuntu. XKB offsets Linux input codes by 8.
    name = ecodes.KEY.get(event.hardware_keycode - 8)
    if isinstance(name, (tuple, list)):
        name = next((alias for alias in name if alias.startswith('KEY_')), None)
    return name if name and name.startswith('KEY_') else None


class ShortcutDialog(Gtk.Dialog):
    def __init__(self, parent):
        super().__init__(title='Grabar combinación', transient_for=parent, modal=True)
        self.set_default_size(400, -1)
        self.add_button('Cancelar', Gtk.ResponseType.CANCEL)
        self.add_button('Volver a grabar', Gtk.ResponseType.REJECT)
        self.add_button('Usar combinación', Gtk.ResponseType.OK)
        self.preview = Gtk.Label(wrap=True, margin=18, xalign=0)
        self.get_content_area().add(self.preview)
        self.connect('key-press-event', self.on_key_press)
        self.connect('key-release-event', self.on_key_release)
        self.connect('focus-out-event', self.on_focus_out)
        self.reset()

    def reset(self):
        self.held = {}
        self.recorded = None
        self.captured_keycode = None
        self.preview.set_text('Pulsa la combinación, por ejemplo Ctrl + Mayús + S. '
                              'Mantén presionados los modificadores mientras pulsas la tecla principal.')
        self.set_response_sensitive(Gtk.ResponseType.OK, False)
        self.set_response_sensitive(Gtk.ResponseType.REJECT, False)

    def on_key_press(self, _dialog, event):
        if self.recorded is not None:
            return event.hardware_keycode == self.captured_keycode
        key = event_key(event)
        if key in MODIFIERS:
            self.held[key] = MODIFIERS[key]
            self.preview.set_text(' + '.join(self.held.values()) + ' + …')
        elif key:
            keymap = Gdk.Keymap.get_for_display(self.get_display())
            translated, base_key, *_ = keymap.translate_keyboard_state(
                event.hardware_keycode, Gdk.ModifierType(0), event.group
            )
            gtk_key = base_key if translated else event.keyval
            key_label = Gtk.accelerator_get_label(gtk_key, Gdk.ModifierType(0))
            label = ' + '.join([*self.held.values(), key_label or key[4:]])
            self.recorded = (label, shortcut(key, *self.held))
            self.captured_keycode = event.hardware_keycode
            self.preview.set_text(label)
            self.set_response_sensitive(Gtk.ResponseType.OK, True)
            self.set_response_sensitive(Gtk.ResponseType.REJECT, True)
        else:
            self.preview.set_text('No se reconoce esa tecla. Prueba otra combinación.')
        return True

    def on_key_release(self, _dialog, event):
        self.held.pop(event_key(event), None)
        if event.hardware_keycode == self.captured_keycode:
            self.captured_keycode = None
            return True
        return self.recorded is None

    def on_focus_out(self, *_):
        self.held.clear()
        self.captured_keycode = None
        return False


def run(*args):
    if not shutil.which('ratbagctl'):
        raise RuntimeError('No se encontró ratbagctl. Instala el paquete ratbagd.')
    try:
        p = subprocess.run(['ratbagctl', *map(str, args)], text=True, capture_output=True, timeout=8)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuntimeError(str(e)) from e
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout or 'ratbagctl devolvió un error').strip())
    return p.stdout.strip()

class App(Gtk.Window):
    def __init__(self):
        super().__init__(title='Mi mouse Logitech')
        self.set_default_size(720, 665)
        self.device = None
        self.custom_action = None
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=20)
        self.add(outer)
        heading = Gtk.Label(label='Mi mouse Logitech', xalign=0)
        heading.get_style_context().add_class('title')
        outer.pack_start(heading, False, False, 0)
        label = Gtk.Label(label='Configura botones del G502 X PLUS con ratbagd.', xalign=0)
        outer.pack_start(label, False, False, 0)
        self.status = Gtk.Label(label='Pulsa Buscar mouse para comenzar.', xalign=0)
        self.status.set_line_wrap(True)
        outer.pack_start(self.status, False, False, 0)
        search = Gtk.Button(label='Buscar mouse y leer botones')
        search.connect('clicked', self.refresh)
        outer.pack_start(search, False, False, 0)
        diagram = Gtk.Fixed()
        diagram.set_halign(Gtk.Align.CENTER)
        diagram.set_size_request(650, 325)
        image = Gtk.Image.new_from_file(str(Path(__file__).resolve().with_name('mapa-g502.png')))
        diagram.put(image, 0, 0)
        self.markers = {}
        for number, (name, x, y) in BUTTON_MAP.items():
            marker = Gtk.Button(label=str(number))
            marker.set_size_request(34, 34)
            marker.set_tooltip_text(name)
            marker.get_accessible().set_name(f'Botón {number} · {name}')
            marker.connect('clicked', self.select_marker, number)
            marker.set_sensitive(False)
            marker.get_style_context().add_class('flat')
            marker.get_style_context().add_class('map-marker')
            diagram.put(marker, x - 1, y - 17)
            self.markers[number] = marker
        css = Gtk.CssProvider()
        css.load_from_data(b'''
            button.map-marker { min-width: 0; min-height: 0; padding: 0;
                border: 1px solid #245384; border-radius: 100%; background: #245384;
                color: white; font-weight: bold; }
            button.map-marker:hover, button.map-marker.suggested-action {
                background: #00738a; border-color: #00738a; color: white; }
        ''')
        for marker in self.markers.values():
            marker.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        outer.pack_start(diagram, False, False, 0)
        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        outer.pack_start(grid, False, False, 0)
        grid.attach(Gtk.Label(label='Botón:', xalign=0), 0, 0, 1, 1)
        self.button = Gtk.ComboBoxText()
        self.button.set_hexpand(True)
        self.button.connect('changed', self.show_button)
        grid.attach(self.button, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label='Nueva acción:', xalign=0), 0, 1, 1, 1)
        self.action = Gtk.ComboBoxText()
        for item in ACTIONS:
            self.action.append(item, item)
        self.action.set_active(0)
        grid.attach(self.action, 1, 1, 1, 1)
        record = Gtk.Button(label='Grabar combinación…')
        record.connect('clicked', self.record_shortcut)
        grid.attach(record, 2, 1, 1, 1)
        self.apply = Gtk.Button(label='Guardar en el mouse')
        self.apply.set_sensitive(False)
        self.apply.connect('clicked', self.save)
        outer.pack_start(self.apply, False, False, 0)
        self.output = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.add(self.output)
        outer.pack_start(scroller, True, True, 0)
        self.write('Busca el mouse para seleccionar un número del mapa. Los nombres indican la posición o la función de fábrica.')
        self.connect('destroy', Gtk.main_quit)

    def write(self, text):
        self.output.get_buffer().set_text(text)

    def select_marker(self, _marker, number):
        self.button.set_active_id(str(number))

    def record_shortcut(self, *_):
        dialog = ShortcutDialog(self)
        dialog.show_all()
        response = dialog.run()
        while response == Gtk.ResponseType.REJECT:
            dialog.reset()
            response = dialog.run()
        if response == Gtk.ResponseType.OK and dialog.recorded:
            label, self.custom_action = dialog.recorded
            if self.action.get_model().iter_n_children(None) > len(ACTIONS):
                self.action.remove(len(ACTIONS))
            self.action.append(CUSTOM_ACTION, f'Macro · {label}')
            self.action.set_active_id(CUSTOM_ACTION)
        dialog.destroy()

    def refresh(self, *_):
        self.device = None
        self.apply.set_sensitive(False)
        self.button.remove_all()
        for marker in self.markers.values():
            marker.set_sensitive(False)
        try:
            listing = run('list')
            matches = []
            for line in listing.splitlines():
                m = re.match(r'^\s*([^:]+):\s*(.*G502 X PLUS.*)$', line, re.I)
                if m: matches.append(m.group(1).strip())
            if len(matches) != 1:
                raise RuntimeError('No se encontró exactamente un G502 X PLUS compatible. Resultado:\n' + (listing or '(sin dispositivos)'))
            self.device = matches[0]
            count_text = run(self.device, 'button', 'count')
            m = re.search(r'\b\d+\b', count_text)
            if not m: raise RuntimeError('No se pudo leer el número de botones: ' + count_text)
            count = int(m.group())
            if not 1 <= count <= 100: raise RuntimeError('Número de botones inesperado: ' + count_text)
            for n in range(count):
                name = BUTTON_MAP[n][0] if n in BUTTON_MAP else ''
                label = f'Botón {n} · {name}' if name else f'Botón {n}'
                self.button.append(str(n), label)
            for number, marker in self.markers.items():
                marker.set_sensitive(number < count)
            self.status.set_text('Mouse detectado. Selecciona un número en el mapa para ver su función actual.')
            self.button.set_active(0)
        except RuntimeError as e:
            self.device = None
            self.status.set_text('No se pudo preparar el mouse.')
            self.write(str(e) + '\n\nComprueba que ratbagd esté activo y que su versión admita el modelo. Consulta LEEME.md.')

    def show_button(self, *_):
        self.apply.set_sensitive(False)
        n = self.button.get_active_id()
        for number, marker in self.markers.items():
            style = marker.get_style_context()
            if str(number) == n:
                style.add_class('suggested-action')
            else:
                style.remove_class('suggested-action')
        if not self.device or n is None: return
        try:
            action = run(self.device, 'button', n, 'action', 'get')
            self.write(f'Botón {n}, acción actual:\n{action}\n\nVerifica que corresponda al botón que quieres cambiar.')
            # Do not touch any button currently assigned to the primary click.
            if n == '0' or re.search(r'\bbutton\s+1\b|\bBTN_LEFT\b', action, re.I):
                self.write(f'Botón {n}\n{action}\n\nEl clic principal está protegido.')
            else: self.apply.set_sensitive(True)
        except RuntimeError as e: self.write('No se pudo leer el botón: ' + str(e))

    def save(self, *_):
        n = self.button.get_active_id()
        choice = self.action.get_active_text()
        action_id = self.action.get_active_id()
        mapping = self.custom_action if action_id == CUSTOM_ACTION else ACTIONS.get(action_id)
        if not self.device or n is None or n == '0' or not mapping: return
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                                   buttons=Gtk.ButtonsType.OK_CANCEL, text=f'¿Guardar «{choice}» en el botón {n}?')
        dialog.format_secondary_text('Esto modifica el perfil activo del mouse. Comprueba la función actual antes de continuar.')
        result = dialog.run()
        dialog.destroy()
        if result != Gtk.ResponseType.OK: return
        try:
            run(self.device, 'button', n, 'action', 'set', *mapping)
            actual = run(self.device, 'button', n, 'action', 'get')
            self.write('Orden enviada. Función que informa el dispositivo:\n' + actual + '\n\nPrueba el botón en una aplicación.')
        except RuntimeError as e:
            self.write('No se pudo guardar o verificar el cambio:\n' + str(e) + '\n\nVuelve a leer la función antes de reintentar.')

if __name__ == '__main__':
    GLib.set_prgname('mi-mouse-logitech')
    Gtk.Window.set_default_icon_name('mi-mouse-logitech')
    App().show_all()
    Gtk.main()
