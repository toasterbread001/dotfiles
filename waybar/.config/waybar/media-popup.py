#!/usr/bin/env python3
import os, sys, subprocess, urllib.parse, urllib.request
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, GLib, GtkLayerShell, GdkPixbuf

PID_FILE = "/tmp/waybar-media-popup.pid"
ART_CACHE = "/tmp/waybar-media-art"

if os.path.exists(PID_FILE):
    try:
        old_pid = int(open(PID_FILE).read().strip())
        os.kill(old_pid, 15)
        os.remove(PID_FILE)
        sys.exit(0)
    except Exception:
        pass

with open(PID_FILE, "w") as f:
    f.write(str(os.getpid()))

def run_ctl(args):
    try:
        return subprocess.check_output(["playerctl"] + args, stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return ""

class MediaPopup(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.last_art_url = None
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 8)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 8)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)

        self.set_size_request(330, 115)

        css = b"""
        window {
            background-color: rgba(0, 0, 0, 0.92);
            border: 1px solid #ffffff;
        }
        label {
            color: #ffffff;
            font-family: "JetBrainsMono Nerd Font", monospace;
        }
        .title {
            font-weight: bold;
            font-size: 12px;
        }
        .artist {
            color: #999999;
            font-size: 11px;
        }
        .art-box {
            border: 1px solid #ffffff;
            background-color: #111111;
        }
        button {
            background: transparent;
            color: #ffffff;
            border: 1px solid #ffffff;
            border-radius: 0px;
            padding: 4px 10px;
            font-size: 12px;
            font-weight: bold;
        }
        button:hover {
            background: #ffffff;
            color: #000000;
        }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        root.set_margin_top(12); root.set_margin_bottom(12)
        root.set_margin_start(12); root.set_margin_end(12)
        self.add(root)

        # Рамка под квадратную обложку 88x88
        self.art_frame = Gtk.Box()
        self.art_frame.get_style_context().add_class("art-box")
        self.art_frame.set_size_request(88, 88)
        self.art_img = Gtk.Image()
        self.art_frame.pack_start(self.art_img, True, True, 0)
        root.pack_start(self.art_frame, False, False, 0)

        # Правая колонка: название, исполнитель и кнопки
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        root.pack_start(right, True, True, 0)

        self.title_lbl = Gtk.Label(xalign=0)
        self.title_lbl.get_style_context().add_class("title")
        self.title_lbl.set_max_width_chars(24)
        self.title_lbl.set_ellipsize(3)

        self.artist_lbl = Gtk.Label(xalign=0)
        self.artist_lbl.get_style_context().add_class("artist")
        self.artist_lbl.set_max_width_chars(24)
        self.artist_lbl.set_ellipsize(3)

        right.pack_start(self.title_lbl, False, False, 0)
        right.pack_start(self.artist_lbl, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btns.set_halign(Gtk.Align.FILL)
        btns.set_valign(Gtk.Align.END)

        self.prev_btn = Gtk.Button(label="")
        self.prev_btn.connect("clicked", lambda _: self.action("previous"))

        self.play_btn = Gtk.Button(label="")
        self.play_btn.connect("clicked", lambda _: self.action("play-pause"))

        self.next_btn = Gtk.Button(label="")
        self.next_btn.connect("clicked", lambda _: self.action("next"))

        for b in (self.prev_btn, self.play_btn, self.next_btn):
            btns.pack_start(b, True, True, 0)
        right.pack_end(btns, False, False, 0)

        # self.connect("focus-out-event", lambda *_: self.quit())
        self.connect("key-press-event", lambda _, e: self.quit() if e.keyval == Gdk.KEY_Escape else None)
        self.update_info()
        GLib.timeout_add(500, self.update_info)
        self.show_all()

    def action(self, cmd):
        subprocess.Popen(["playerctl", cmd])
        GLib.timeout_add(150, self.update_info)

    def load_art(self, url):
        if url == self.last_art_url:
            return
        self.last_art_url = url
        if not url:
            self.art_img.clear()
            return
        try:
            path = None
            if url.startswith("file://"):
                path = urllib.parse.unquote(url[7:])
            elif url.startswith("http://") or url.startswith("https://"):
                urllib.request.urlretrieve(url, ART_CACHE)
                path = ART_CACHE
            if path and os.path.exists(path):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 88, 88, False)
                self.art_img.set_from_pixbuf(pb)
        except Exception:
            self.art_img.clear()

    def update_info(self):
        title = run_ctl(["metadata", "--format", "{{title}}"]) or "Ничего не играет"
        artist = run_ctl(["metadata", "--format", "{{artist}}"]) or "—"
        status = run_ctl(["status"])
        art_url = run_ctl(["metadata", "--format", "{{mpris:artUrl}}"])

        self.title_lbl.set_text(title)
        self.artist_lbl.set_text(artist)
        self.play_btn.set_label("" if status == "Playing" else "")
        self.load_art(art_url)
        return True

    def quit(self):
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
        Gtk.main_quit()

MediaPopup()
Gtk.main()
