-- Hyprland 0.57+ configuration migrated from the saved personal .conf.
-- Edit ~/dotfiles/hypr/hyprland.lua; ~/.config/hypr/hyprland.lua links here.
-- Refer to the wiki for more information.
-- https://wiki.hypr.land/configuring/

-- Please note not all available settings / options are set here.
-- For a full list, see the wiki

-- You can (and should!!) split this configuration into multiple files
-- Create your files separately and then require them like this:
-- require("myColors")


------------------
---- MONITORS ----
------------------

-- See https://wiki.hypr.land/configuring/core/monitors/
-- Match EDID descriptions, so changing HDMI/DP ports does not swap profiles.
local oled = "desc:Samsung Electric Company Odyssey G61SH"
local lg = "desc:LG Electronics LG ULTRAWIDE"
local samsung = "desc:Samsung Electric Company LF24T35"

-- Samsung 1080p screen to the right of the OLED; LG above the Samsung.
-- Keep the existing 320px LG offset. Coordinates are logical pixels (scale 1).
-- 239.76Hz is the advertised HDMI mode for the nominal 240Hz OLED.
-- Keep 8-bit SDR and VRR off until HDMI/DP stability has been tested.
hl.monitor({ output = oled, mode = "2560x1440@239.76", position = "0x1080", scale = 1, bitdepth = 8, vrr = 0, cm = "srgb" })
hl.monitor({ output = lg, mode = "2560x1080@60", position = "2880x0", scale = 1, bitdepth = 8, vrr = 0 })
hl.monitor({ output = samsung, mode = "1920x1080@60", position = "2560x1080", scale = 1, bitdepth = 8, vrr = 0 })
-- An unknown or replacement display must remain usable.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })

-- Hyprland has no X11-style primary flag. Start the pointer on the gaming screen.
hl.config({ cursor = { default_monitor = oled }, binds = {
    window_direction_monitor_fallback = true,
    workspace_back_and_forth = 2,
} })

-- Only the landing workspace persists. Other slots are created on demand.
-- Native monitor lifecycle handling evacuates disconnected displays and remembers
-- their active workspace when the same output reconnects.
local workspace_groups = { { oled, 1 }, { lg, 6 }, { samsung, 11 } }
for _, group in ipairs(workspace_groups) do
    for id = group[2], group[2] + 4 do
        hl.workspace_rule({ workspace = tostring(id), monitor = group[1],
            default = id == group[2], persistent = id == group[2] })
    end
end

-- Rebind existing numbered workspaces after a missing monitor returns, including
-- HDMI-to-DP changes (native reconnect history is keyed by connector name).
-- This also migrates the old unbound workspaces on the first config reload.
local function restore_workspace_outputs()
    for _, group in ipairs(workspace_groups) do
        local monitor = hl.get_monitor(group[1])
        if monitor and monitor.enabled then
            for _, workspace in ipairs(hl.get_workspaces()) do
                local id = workspace.id
                if id and not workspace.special and id >= group[2] and id < group[2] + 5
                    and workspace.monitor ~= monitor then
                    hl.dispatch(hl.dsp.workspace.move({ workspace = workspace, monitor = monitor }))
                end
            end
        end
    end
end
hl.on("monitor.added", restore_workspace_outputs)
hl.on("hyprland.start", restore_workspace_outputs)
hl.on("config.reloaded", restore_workspace_outputs)



---------------------
---- MY PROGRAMS ----
---------------------

-- Set programs that you use
local terminal    = "ghostty"
local fileManager = "thunar"
local menu        = "~/.local/bin/app-launcher.sh"


-------------------
---- AUTOSTART ----
-------------------

-- See https://wiki.hypr.land/configuring/core/autostart/

-- Autostart necessary processes (like notifications daemons, status bars, etc.)
-- Or execute your favorite apps at launch like this:
--
-- Runs once per compositor session, never on a config reload.
hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP")
    hl.exec_cmd("systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP")
    hl.exec_cmd("~/.local/bin/desktop-bar.sh ensure")
    hl.exec_cmd("solaar --window=hide")
    hl.exec_cmd("~/.local/bin/restore-wallpaper.sh")
    hl.exec_cmd("/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1")
    hl.exec_cmd("pactl load-module module-null-sink sink_name=DM_Mixer sink_properties=device.description=DM_Mixer")
    hl.exec_cmd("pw-metadata -n settings 0 clock.force-rate 48000")
end)


-- On reload, recover a missing bar or refresh it after its config changes.
hl.on("config.reloaded", function()
    hl.exec_cmd("~/.local/bin/desktop-bar.sh ensure")
end)

-------------------------------
---- ENVIRONMENT VARIABLES ----
-------------------------------

-- See https://wiki.hypr.land/configuring/core/environment-variables/

hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("GTK_THEME", "catppuccin-mocha-blue-standard+default")
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")


-----------------------
----- PERMISSIONS -----
-----------------------

-- See https://wiki.hypr.land/configuring/core/advanced-configuration/permissions/
-- Please note permission changes here require a Hyprland restart and are not applied on-the-fly
-- for security reasons

-- hl.config({
--   ecosystem = {
--     enforce_permissions = true,
--   },
-- })

-- hl.permission("/usr/(bin|local/bin)/grim", "screencopy", "allow")
-- hl.permission("/usr/(lib|libexec|lib64)/xdg-desktop-portal-hyprland", "screencopy", "allow")
-- hl.permission("/usr/(bin|local/bin)/hyprpm", "plugin", "allow")


-----------------------
---- LOOK AND FEEL ----
-----------------------

-- Refer to https://wiki.hypr.land/configuring/core/config-options/
hl.config({
    general = {
        gaps_in  = 2,
        gaps_out = 5,

        border_size = 1,

        col = {
            active_border   = { colors = {"rgba(89b4faee)", "rgba(cba6f7ee)"}, angle = 45 },
            inactive_border = "rgba(6c708688)",
        },

        -- Set to true to enable resizing windows by clicking and dragging on borders and gaps
        resize_on_border = false,

        -- Please see https://wiki.hypr.land/configuring/extra/tearing/ before you turn this on
        allow_tearing = false,

        layout = "dwindle",
    },

    decoration = {
        rounding       = 10,
        rounding_power = 2,

        -- Change transparency of focused and unfocused windows
        active_opacity   = 1.0,
        inactive_opacity = 1.0,

        shadow = {
            enabled      = true,
            range        = 4,
            render_power = 3,
            color        = 0xee1a1a1a,
        },

        blur = {
            enabled   = true,
            size      = 3,
            passes    = 1,
            vibrancy  = 0.1696,
        },
    },

    animations = {
        enabled = true,
    },
})

-- Default curves and animations, see https://wiki.hypr.land/configuring/core/animations/
hl.curve("easeOutQuint",   { type = "bezier", points = { {0.23, 1},    {0.32, 1}    } })
hl.curve("easeInOutCubic", { type = "bezier", points = { {0.65, 0.05}, {0.36, 1}    } })
hl.curve("linear",         { type = "bezier", points = { {0, 0},       {1, 1}       } })
hl.curve("almostLinear",   { type = "bezier", points = { {0.5, 0.5},   {0.75, 1}    } })
hl.curve("quick",          { type = "bezier", points = { {0.15, 0},    {0.1, 1}     } })

-- Default springs
hl.curve("easy",           { type = "spring", mass = 1, stiffness = 238.1191, damping = 24.21279333 })

hl.animation({ leaf = "global",        enabled = true,  speed = 10,   bezier = "default" })
hl.animation({ leaf = "border",        enabled = true,  speed = 5.39, bezier = "easeOutQuint" })
hl.animation({ leaf = "windows",       enabled = true,  speed = 4.79, bezier = "easeOutQuint" })
hl.animation({ leaf = "windowsIn",     enabled = true,  speed = 4.1,  bezier = "easeOutQuint",         style = "popin 87%" })
hl.animation({ leaf = "windowsOut",    enabled = true,  speed = 1.49, bezier = "linear",       style = "popin 87%" })
hl.animation({ leaf = "fadeIn",        enabled = true,  speed = 1.73, bezier = "almostLinear" })
hl.animation({ leaf = "fadeOut",       enabled = true,  speed = 1.46, bezier = "almostLinear" })
hl.animation({ leaf = "fade",          enabled = true,  speed = 3.03, bezier = "quick" })
hl.animation({ leaf = "layers",        enabled = true,  speed = 3.81, bezier = "easeOutQuint" })
hl.animation({ leaf = "layersIn",      enabled = true,  speed = 4,    bezier = "easeOutQuint", style = "fade" })
hl.animation({ leaf = "layersOut",     enabled = true,  speed = 1.5,  bezier = "linear",       style = "fade" })
hl.animation({ leaf = "fadeLayersIn",  enabled = true,  speed = 1.79, bezier = "almostLinear" })
hl.animation({ leaf = "fadeLayersOut", enabled = true,  speed = 1.39, bezier = "almostLinear" })
hl.animation({ leaf = "workspaces",    enabled = true,  speed = 1.94, bezier = "almostLinear", style = "fade" })
hl.animation({ leaf = "workspacesIn",  enabled = true,  speed = 1.21, bezier = "almostLinear", style = "fade" })
hl.animation({ leaf = "workspacesOut", enabled = true,  speed = 1.94, bezier = "almostLinear", style = "fade" })
hl.animation({ leaf = "zoomFactor",    enabled = true,  speed = 7,    bezier = "quick" })

-- Ref https://wiki.hypr.land/configuring/core/rules/workspace-rules/
-- "Smart gaps" / "No gaps when only"
-- uncomment all if you wish to use that.
-- hl.workspace_rule({ workspace = "w[tv1]", gaps_out = 0, gaps_in = 0 })
-- hl.workspace_rule({ workspace = "f[1]",   gaps_out = 0, gaps_in = 0 })
-- hl.window_rule({
--     name  = "no-gaps-wtv1",
--     match = { float = false, workspace = "w[tv1]" },
--     border_size = 0,
--     rounding    = 0,
-- })
-- hl.window_rule({
--     name  = "no-gaps-f1",
--     match = { float = false, workspace = "f[1]" },
--     border_size = 0,
--     rounding    = 0,
-- })

-- See https://wiki.hypr.land/configuring/layouts/dwindle-layout/ for more
hl.config({
    dwindle = {
        preserve_split = true, -- You probably want this
    },
})

-- See https://wiki.hypr.land/configuring/layouts/master-layout/ for more
hl.config({
    master = {
        new_status = "master",
    },
})

-- See https://wiki.hypr.land/configuring/layouts/scrolling-layout/ for more
hl.config({
    scrolling = {
        fullscreen_on_one_column = true,
    },
})

----------------
----  MISC  ----
----------------

hl.config({
    misc = {
        force_default_wallpaper = -1,    -- Set to 0 or 1 to disable the anime mascot wallpapers
        disable_hyprland_logo   = false, -- If true disables the random hyprland logo / anime girl background. :(
    },
})


----------------
---- LAYERS ----
----------------

hl.config({
    layers = {
        allow_new_top_layers_over_existing_fullscreen = true, -- Set to false to make newly mapped top layers render below existing covering fullscreen window
    },
})


---------------
---- INPUT ----
---------------

hl.config({
    input = {
        kb_layout  = "us,gr",
        kb_variant = ",",
        kb_model   = "",
        kb_options = "grp:alt_shift_toggle",
        kb_rules   = "",

        follow_mouse = 1,

        sensitivity = 0, -- -1.0 - 1.0, 0 means no modification.

        touchpad = {
            natural_scroll = false,
        },
    },
})



---------------------
---- KEYBINDINGS ----
---------------------

local mainMod = "SUPER" -- Windows key

-- OpenHyprWhisper: press once to record, again to transcribe and paste.
hl.bind(mainMod .. " + Y", hl.dsp.exec_cmd("~/.local/bin/ohw toggle"), { description = "Dictation: toggle" })
hl.bind(mainMod .. " + SHIFT + Y", hl.dsp.exec_cmd("~/.local/bin/ohw cancel"), { description = "Dictation: cancel" })

hl.bind(mainMod .. " + Return", hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + W", hl.dsp.window.close())
hl.bind(mainMod .. " + E", hl.dsp.exec_cmd(fileManager))
hl.bind(mainMod .. " + P", hl.dsp.window.pseudo())
hl.bind(mainMod .. " + J", hl.dsp.layout("togglesplit"))
hl.bind(mainMod .. " + Space", hl.dsp.exec_cmd(menu))
hl.bind(mainMod .. " + ALT + Space", hl.dsp.exec_cmd("~/.local/bin/app-launcher.sh browse"))
hl.bind("ALT + Tab", hl.dsp.exec_cmd("wofi --show window"))
hl.bind(mainMod .. " + X", hl.dsp.exec_cmd("~/.local/bin/power-menu.sh"))
hl.bind(mainMod .. " + SHIFT + L", hl.dsp.exec_cmd("hyprlock"))
hl.bind(mainMod .. " + B", hl.dsp.exec_cmd("~/.local/bin/wallpaper-switcher.sh"))
hl.bind(mainMod .. " + SHIFT + B", hl.dsp.exec_cmd("~/.local/bin/random-wallpaper.sh"))

-- Save and copy screenshots. mkdir also covers a fresh install.
for key, target in pairs({ S = "area", A = "active", D = "screen" }) do
    hl.bind(mainMod .. " + SHIFT + " .. key, hl.dsp.exec_cmd(
        'mkdir -p "$HOME/Pictures/screenshots" && grimblast --notify copysave '
        .. target .. ' "$HOME/Pictures/screenshots/screenshot_$(date +%Y%m%d_%H%M%S).png"'))
end

hl.bind(mainMod .. " + V", hl.dsp.window.float({ action = "toggle" }))
hl.bind(mainMod .. " + C", hl.dsp.window.center())
hl.bind(mainMod .. " + F", hl.dsp.window.fullscreen({ action = "toggle", mode = "maximized" }))
hl.bind(mainMod .. " + SHIFT + F", hl.dsp.window.fullscreen({ action = "toggle", mode = "fullscreen" }))

-- Native directional focus/movement: tile first, adjacent monitor at the edge.
for _, direction in ipairs({ "left", "right", "up", "down" }) do
    hl.bind(mainMod .. " + " .. direction, hl.dsp.focus({ direction = direction }))
    hl.bind(mainMod .. " + SHIFT + " .. direction, hl.dsp.window.move({ direction = direction }))
end

-- Direct access to the left display's workspaces without changing 1-0 shortcuts.
for slot = 1, 5 do
    hl.bind(mainMod .. " + F" .. slot, hl.dsp.focus({ workspace = slot + 10 }))
    hl.bind(mainMod .. " + SHIFT + F" .. slot, hl.dsp.window.move({ workspace = slot + 10 }))
    -- Monitor-relative slots: 1-5 on OLED, 6-10 on LG, 11-15 on left display.
    hl.bind(mainMod .. " + CTRL + " .. slot, hl.dsp.focus({ workspace = "r~" .. slot }))
    hl.bind(mainMod .. " + CTRL + SHIFT + " .. slot, hl.dsp.window.move({ workspace = "r~" .. slot }))
end
-- Cycle only workspaces already open on this monitor; revisit local history.
hl.bind(mainMod .. " + Page_Down", hl.dsp.focus({ workspace = "m+1" }))
hl.bind(mainMod .. " + Page_Up", hl.dsp.focus({ workspace = "m-1" }))
hl.bind(mainMod .. " + Tab", hl.dsp.focus({ workspace = "previous_per_monitor" }))

-- Switch workspaces with mainMod + [0-9]
-- Move active window to a workspace with mainMod + SHIFT + [0-9]
for i = 1, 10 do
    local key = i % 10 -- 10 maps to key 0
    hl.bind(mainMod .. " + " .. key,             hl.dsp.focus({ workspace = i}))
    hl.bind(mainMod .. " + SHIFT + " .. key,     hl.dsp.window.move({ workspace = i }))
end

-- Example special workspace (scratchpad)
hl.bind(mainMod .. " + grave",         hl.dsp.workspace.toggle_special("magic"))
hl.bind(mainMod .. " + SHIFT + grave", hl.dsp.window.move({ workspace = "special:magic" }))

-- Scroll only through existing workspaces on the focused monitor
hl.bind(mainMod .. " + mouse_down", hl.dsp.focus({ workspace = "m+1" }))
hl.bind(mainMod .. " + mouse_up",   hl.dsp.focus({ workspace = "m-1" }))

-- Move/resize windows with mainMod + LMB/RMB and dragging
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Laptop multimedia keys for volume and LCD brightness
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"), { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),      { locked = true, repeating = true })
hl.bind("XF86AudioMute",        hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),     { locked = true, repeating = true })
hl.bind("XF86AudioMicMute",     hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),   { locked = true, repeating = true })
hl.bind("XF86MonBrightnessUp",  hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"),                  { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown",hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"),                  { locked = true, repeating = true })

-- Requires playerctl
hl.bind("XF86AudioNext",  hl.dsp.exec_cmd("playerctl next"),       { locked = true })
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPlay",  hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPrev",  hl.dsp.exec_cmd("playerctl previous"),   { locked = true })



-- Shared theme override, generated by the theme picker. Optional on first install.
local theme_file = os.getenv("HOME") .. "/.config/desktop-theme/hyprland.lua"
local theme_chunk = loadfile(theme_file)
if theme_chunk then theme_chunk() end

hl.bind(mainMod .. " + CTRL + T", hl.dsp.exec_cmd("~/.local/bin/desktop-theme.py"))

-- Idle-only OLED layer: opaque immediately, with no blur, dimming or layout zone.
hl.layer_rule({ name = "oled-protection", match = { namespace = "oled-protect" },
    no_anim = true, blur = false, dim_around = false, order = 1000 })
