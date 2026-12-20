import json
import os
import random
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, Gdk, Gio, GLib

ICON_NAME = "io.github.Susam1212.Roller"

THEMES = {
    "classic": ("Default", "#ffffff", "#d0d7de", "#1c71d8", "#15539e"),
    "blue": ("Blue", "#eaf2fb", "#c5d9f1", "#1c71d8", "#15539e"),
    "green": ("Green", "#edf7ed", "#c6e3c6", "#26a269", "#1d7d51"),
    "purple": ("Purple", "#f3eefc", "#d8c9f0", "#813d9c", "#632d78"),
    "amber": ("Amber", "#fdf6e7", "#f2ddb2", "#c98a00", "#9e6c00"),
    "orange": ("Orange", "#fff2e6", "#f7d0ad", "#e66100", "#b84d00"),
    "gray": ("Gray", "#f6f5f4", "#deddda", "#5e5c64", "#46444b"),
}

DELETE_THEME = ("#fdecec", "#f5b7b1", "#e01b24", "#b5121b")

SIDE_COUNTS = [2, 4, 6, 8, 10, 12, 20]


class DieWidget(Gtk.Box):
    """A single square die with click-to-roll and an outer corner remove button."""

    def __init__(self, initial_sides=6, on_roll_single=None, on_delete=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.START)
        self.set_hexpand(False)
        self.add_css_class("die-slot")

        self._on_roll_single = on_roll_single
        self._on_delete = on_delete
        self._delete_mode = False

        outer_overlay = Gtk.Overlay()
        outer_overlay.set_halign(Gtk.Align.CENTER)
        outer_overlay.set_valign(Gtk.Align.CENTER)
        outer_overlay.set_hexpand(False)

        self.die_button = Gtk.Button()
        self.die_button.set_halign(Gtk.Align.CENTER)
        self.die_button.set_valign(Gtk.Align.CENTER)
        self.die_button.set_hexpand(False)
        self.die_button.set_can_focus(False)
        self.die_button.add_css_class("die-face")
        self.die_button.connect("clicked", self._handle_die_clicked)

        self.result_label = Gtk.Label(label=str(initial_sides))
        self.result_label.set_halign(Gtk.Align.CENTER)
        self.result_label.set_valign(Gtk.Align.CENTER)
        self.result_label.add_css_class("die-number")
        self.die_button.set_child(self.result_label)

        outer_overlay.set_child(self.die_button)

        self.remove_button = Gtk.Button()
        self.remove_button.add_css_class("circular")
        self.remove_button.add_css_class("die-corner-remove")
        self.remove_button.set_tooltip_text("Remove die")
        self.remove_button.set_halign(Gtk.Align.END)
        self.remove_button.set_valign(Gtk.Align.START)
        self.remove_button.set_visible(False)
        self.remove_button.connect("clicked", self._handle_remove_clicked)

        x_label = Gtk.Label(label="×")
        x_label.set_halign(Gtk.Align.CENTER)
        x_label.set_valign(Gtk.Align.CENTER)
        x_label.add_css_class("die-remove-x")
        self.remove_button.set_child(x_label)

        outer_overlay.add_overlay(self.remove_button)
        self.append(outer_overlay)

        options = [f"{n} Sides" for n in SIDE_COUNTS]
        self.selector = Gtk.DropDown.new_from_strings(options)
        self.selector.set_selected(SIDE_COUNTS.index(initial_sides))
        self.selector.set_halign(Gtk.Align.CENTER)
        self.selector.set_hexpand(False)
        self.append(self.selector)

        self.update_delete_mode(False)

    def update_delete_mode(self, delete_active):
        self._delete_mode = delete_active
        self.remove_button.set_visible(self._delete_mode)
        self.die_button.set_sensitive(not self._delete_mode)
        self.selector.set_sensitive(not self._delete_mode)

    def _handle_die_clicked(self, _button):
        if not self._delete_mode:
            val, sides = self.roll()
            if self._on_roll_single is not None:
                self._on_roll_single(self, val, sides)

    def _handle_remove_clicked(self, _button):
        if self._on_delete is not None:
            self._on_delete(self)

    def get_sides(self):
        return SIDE_COUNTS[self.selector.get_selected()]

    def roll(self):
        sides = self.get_sides()
        value = random.randint(1, sides)
        self.result_label.set_label(str(value))
        return value, sides


class RollerWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.set_title("Roller")
        self.set_icon_name(ICON_NAME)
        self.set_default_size(360, 580)
        self.set_size_request(280, 380)
        self.add_css_class("roller-window")

        self._register_icon_path()

        self.css_provider = Gtk.CssProvider()
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display,
                self.css_provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

        self.current_theme = self._load_saved_theme()

        theme_action = Gio.SimpleAction.new_stateful(
            "theme",
            GLib.VariantType.new("s"),
            GLib.Variant.new_string(self.current_theme),
        )
        theme_action.connect("activate", self.on_theme_activated)
        self.add_action(theme_action)

        about_action = Gio.SimpleAction.new("about", None)
        about_action.connect("activate", self.on_about_activated)
        self.add_action(about_action)

        self.apply_theme(self.current_theme, edit_mode=False)

        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)

        header = Adw.HeaderBar()

        self.delete_toggle = Gtk.ToggleButton()
        self.delete_toggle.set_icon_name("user-trash-symbolic")
        self.delete_toggle.set_tooltip_text("Delete Dice")
        self.delete_toggle.set_sensitive(False)
        self.delete_toggle.connect("toggled", self.on_delete_toggled)
        header.pack_start(self.delete_toggle)

        self.menu_button = Gtk.MenuButton()
        self.menu_button.set_icon_name("open-menu-symbolic")
        self.menu_button.set_tooltip_text("Menu")
        self.menu_button.set_menu_model(self.build_menu())
        header.pack_end(self.menu_button)
        toolbar_view.add_top_bar(header)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        toolbar_view.set_content(scrolled)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(720)
        clamp.set_tightening_threshold(400)
        clamp.set_margin_top(24)
        clamp.set_margin_bottom(24)
        clamp.set_margin_start(16)
        clamp.set_margin_end(16)
        scrolled.set_child(clamp)

        self.main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        self.main_box.set_valign(Gtk.Align.CENTER)
        self.main_box.set_halign(Gtk.Align.CENTER)
        clamp.set_child(self.main_box)

        self.dice_flow = Gtk.FlowBox()
        self.dice_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.dice_flow.set_homogeneous(False)
        self.dice_flow.set_row_spacing(20)
        self.dice_flow.set_column_spacing(20)
        self.dice_flow.set_min_children_per_line(1)
        self.dice_flow.set_max_children_per_line(1)
        self.dice_flow.set_halign(Gtk.Align.CENTER)
        self.dice_flow.set_valign(Gtk.Align.CENTER)
        self.main_box.append(self.dice_flow)

        self.status_label = Gtk.Label(label="Ready to roll a 6-sided die.")
        self.status_label.add_css_class("dim-label")
        self.status_label.set_wrap(True)
        self.status_label.set_justify(Gtk.Justification.CENTER)
        self.status_label.set_halign(Gtk.Align.CENTER)
        self.main_box.append(self.status_label)

        self.tap_notice_label = Gtk.Label(
            label="Tip: Tap or click any die to roll only that die."
        )
        self.tap_notice_label.add_css_class("caption")
        self.tap_notice_label.add_css_class("dim-label")
        self.tap_notice_label.set_wrap(True)
        self.tap_notice_label.set_justify(Gtk.Justification.CENTER)
        self.tap_notice_label.set_halign(Gtk.Align.CENTER)
        self.main_box.append(self.tap_notice_label)

        self.action_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.action_row.set_halign(Gtk.Align.CENTER)
        self.action_row.set_valign(Gtk.Align.CENTER)
        self.action_row.set_hexpand(False)

        self.roll_button = Gtk.Button(label="Roll Die")
        self.roll_button.add_css_class("themed-button")
        self.roll_button.add_css_class("pill")
        self.roll_button.set_halign(Gtk.Align.CENTER)
        self.roll_button.set_valign(Gtk.Align.FILL)
        self.roll_button.set_hexpand(False)
        self.roll_button.connect("clicked", self.on_primary_action_clicked)
        self.action_row.append(self.roll_button)

        self.add_button = Gtk.Button(label="+")
        self.add_button.add_css_class("themed-button")
        self.add_button.add_css_class("circular")
        self.add_button.add_css_class("add-die-btn")
        self.add_button.set_tooltip_text("Add Die")
        self.add_button.set_halign(Gtk.Align.CENTER)
        self.add_button.set_valign(Gtk.Align.FILL)
        self.add_button.set_hexpand(False)
        self.add_button.connect("clicked", self.on_add_die)
        self.action_row.append(self.add_button)

        self.main_box.append(self.action_row)

        self.dice = []
        self.add_die()

    def _config_file_path(self):
        config_dir = os.path.join(GLib.get_user_config_dir(), ICON_NAME)
        return os.path.join(config_dir, "settings.json")

    def _load_saved_theme(self):
        path = self._config_file_path()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            saved = data.get("theme")
            if isinstance(saved, str) and saved in THEMES:
                return saved
        except (OSError, ValueError, TypeError):
            pass
        return "classic"

    def _save_theme(self, theme_key):
        path = self._config_file_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"theme": theme_key}, f)
        except OSError:
            pass

    def _register_icon_path(self):
        display = Gdk.Display.get_default()
        if display is None:
            return
        icon_theme = Gtk.IconTheme.get_for_display(display)
        candidate_dirs = [
            os.path.abspath("data/icons/hicolor/scalable/apps"),
            os.path.abspath("data/icons"),
            os.path.abspath("."),
        ]
        for path in candidate_dirs:
            if os.path.isdir(path):
                icon_theme.add_search_path(path)

    def build_menu(self):
        menu = Gio.Menu()

        theme_section = Gio.Menu()
        for key, (label, _bg, _border, _accent, _hover) in THEMES.items():
            item = Gio.MenuItem.new(label, "win.theme")
            item.set_action_and_target_value("win.theme", GLib.Variant.new_string(key))
            theme_section.append_item(item)
        menu.append_section("Theme Color", theme_section)

        app_section = Gio.Menu()
        app_section.append("About Roller", "win.about")
        menu.append_section(None, app_section)

        return menu

    def apply_theme(self, theme_key, edit_mode=False):
        if edit_mode:
            bg, border, accent, hover = DELETE_THEME
        else:
            _label, bg, border, accent, hover = THEMES.get(theme_key, THEMES["classic"])

        css = f"""
        window.roller-window {{
            background-color: {bg};
            transition: background-color 220ms ease;
        }}
        .die-slot {{
            border-radius: 24px;
            padding: 14px;
        }}
        button.die-face {{
            background-color: #ffffff;
            border: 2px solid {border};
            border-radius: 20px;
            box-shadow: 0 4px 10px rgba(0, 0, 0, 0.08);
            outline-width: 0;
            padding: 24px;
            min-width: 68px;
            min-height: 68px;
            transition: border-color 200ms ease, box-shadow 200ms ease;
        }}
        button.die-face:hover,
        button.die-face:focus,
        button.die-face:focus-visible {{
            outline-width: 0;
            box-shadow: 0 4px 10px rgba(0, 0, 0, 0.08);
            border-color: {accent};
        }}
        .die-number {{
            font-size: 44px;
            font-weight: bold;
            color: {accent};
        }}
        button.themed-button {{
            background-color: {accent};
            color: #ffffff;
            transition: background-color 200ms ease, color 200ms ease;
        }}
        button.themed-button:hover,
        button.themed-button:active {{
            background-color: {hover};
            color: #ffffff;
        }}
        button.roll-action-btn {{
            min-height: 44px;
        }}
        button.add-die-btn {{
            min-width: 44px;
            min-height: 44px;
            padding: 0;
            font-size: 20px;
            font-weight: bold;
        }}
        button.die-corner-remove {{
            background-color: #f9b4b8;
            border: 2px solid #f28b92;
            opacity: 1.0;
            margin-top: -12px;
            margin-right: -12px;
            min-width: 34px;
            min-height: 34px;
            padding: 0;
        }}
        button.die-corner-remove:hover,
        button.die-corner-remove:active {{
            background-color: #f4979d;
            border-color: #e66b74;
            opacity: 1.0;
        }}
        .die-remove-x {{
            color: #c01c28;
            font-size: 20px;
            font-weight: bold;
        }}
        """.encode("utf-8")
        self.css_provider.load_from_data(css)

    def on_theme_activated(self, action, parameter):
        if parameter is None:
            return
        theme_key = parameter.get_string()
        if theme_key in THEMES:
            action.set_state(parameter)
            self.current_theme = theme_key
            self._save_theme(theme_key)
            delete_active = len(self.dice) > 1 and self.delete_toggle.get_active()
            self.apply_theme(self.current_theme, edit_mode=delete_active)

    def on_about_activated(self, _action, _parameter):
        about = Adw.AboutDialog(
            application_name="Roller",
            application_icon=ICON_NAME,
            developer_name="Susam1212",
            version="0.1.0",
            comments="A simple, adaptive die roller for GNOME.",
            license_type=Gtk.License.GPL_3_0,
        )
        about.present(self)

    def update_flow_columns(self):
        count = len(self.dice)
        if count <= 1:
            self.dice_flow.set_min_children_per_line(1)
            self.dice_flow.set_max_children_per_line(1)
        else:
            self.dice_flow.set_min_children_per_line(1)
            self.dice_flow.set_max_children_per_line(4)

    def update_action_labels(self, delete_active):
        if delete_active:
            self.roll_button.set_label("Exit Delete Mode")
            self.add_button.set_visible(False)
        else:
            self.roll_button.set_label("Roll All" if len(self.dice) > 1 else "Roll Die")
            self.add_button.set_visible(True)
            self.add_button.set_tooltip_text(
                "Add Dice" if len(self.dice) > 1 else "Add Die"
            )

    def sync_delete_mode(self):
        can_delete = len(self.dice) > 1
        self.delete_toggle.set_sensitive(can_delete)

        if not can_delete and self.delete_toggle.get_active():
            self.delete_toggle.set_active(False)
            return

        delete_active = self.delete_toggle.get_active() and can_delete
        self.apply_theme(self.current_theme, edit_mode=delete_active)

        self.delete_toggle.set_visible(not delete_active)
        self.menu_button.set_visible(not delete_active)
        self.status_label.set_visible(not delete_active)
        self.tap_notice_label.set_visible(not delete_active)
        self.update_action_labels(delete_active)

        for die in self.dice:
            die.update_delete_mode(delete_active)

    def on_delete_toggled(self, _toggle):
        self.sync_delete_mode()

    def on_primary_action_clicked(self, button):
        if len(self.dice) > 1 and self.delete_toggle.get_active():
            self.delete_toggle.set_active(False)
        else:
            self.on_roll_clicked(button)

    def on_single_die_rolled(self, die, value, sides):
        idx = self.dice.index(die) + 1 if die in self.dice else 1
        if len(self.dice) == 1:
            self.status_label.set_label(f"Rolled a {value} on the {sides}-sided die.")
        else:
            self.status_label.set_label(f"Rolled a {value} on die #{idx} ({sides}-sided).")

    def remove_specific_die(self, die):
        if len(self.dice) <= 1 or die not in self.dice:
            return
        self.dice.remove(die)
        parent = die.get_parent()
        if isinstance(parent, Gtk.FlowBoxChild):
            self.dice_flow.remove(parent)
        self.update_flow_columns()
        self.sync_delete_mode()
        if len(self.dice) == 1:
            sides = self.dice[0].get_sides()
            self.status_label.set_label(f"Ready to roll a {sides}-sided die.")
        else:
            self.status_label.set_label(f"Ready to roll {len(self.dice)} dice.")

    def add_die(self):
        die = DieWidget(
            initial_sides=6,
            on_roll_single=self.on_single_die_rolled,
            on_delete=self.remove_specific_die,
        )
        self.dice.append(die)
        self.dice_flow.append(die)
        self.update_flow_columns()
        self.sync_delete_mode()

    def on_add_die(self, _button):
        if len(self.dice) < 12:
            self.add_die()
            self.status_label.set_label(f"Ready to roll {len(self.dice)} dice.")

    def on_roll_clicked(self, _button):
        results = [die.roll() for die in self.dice]
        if len(results) == 1:
            val, sides = results[0]
            self.status_label.set_label(f"Rolled a {val} on the {sides}-sided die.")
        else:
            total = sum(val for val, _ in results)
            rolls_text = ", ".join(str(val) for val, _ in results)
            self.status_label.set_label(f"Rolled {rolls_text} (total: {total}).")
