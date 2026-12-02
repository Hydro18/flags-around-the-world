# Windows-specific window setup: sharp rendering with screen scaling, taskbar icon,
# dark title bar and centering on the screen. On other systems these functions do nothing special.
import sys


# tell Windows that the program handles screen scaling itself, so text and images are not stretched
# (and blurred) when the display scaling is above 100%
def enable_dpi_awareness():
    if sys.platform == "win32":
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # Windows 8.1 and later
        except (AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()  # older Windows


# give the program its own identity on Windows, so the taskbar shows its icon and not Python's
def set_app_id():
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("flags_around_the_world")


# make the title bar dark on Windows 10 and 11 (on Windows 11 it gets exactly caption_color, "#rrggbb")
def set_dark_title_bar(window, caption_color):
    if sys.platform != "win32":
        return
    import ctypes

    hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
    set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute

    dark_mode = ctypes.c_int(1)
    # DWMWA_USE_IMMERSIVE_DARK_MODE is 20, but 19 on older Windows 10 versions
    for attribute in (20, 19):
        if set_attribute(hwnd, attribute, ctypes.byref(dark_mode), ctypes.sizeof(dark_mode)) == 0:
            break

    # DWMWA_CAPTION_COLOR (35, Windows 11 only): the color is written as 0x00BBGGRR
    red, green, blue = (int(caption_color[i : i + 2], 16) for i in (1, 3, 5))
    color = ctypes.c_int(blue << 16 | green << 8 | red)
    set_attribute(hwnd, 35, ctypes.byref(color), ctypes.sizeof(color))


# return the part of the screen not covered by the taskbar as (x, y, width, height)
def get_work_area(window):
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        SPI_GETWORKAREA = 0x0030
        rect = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
    # other systems: use the whole screen
    return 0, 0, window.winfo_screenwidth(), window.winfo_screenheight()


# show the window at the center of the work area (shrinking it if the screen is too small),
# with a dark title bar
def center_window(window, width, height, caption_color):
    area_x, area_y, area_width, area_height = get_work_area(window)
    width = min(width, int(area_width * 0.9))
    height = min(height, int(area_height * 0.85))
    window.geometry(f"{width}x{height}+{area_x + (area_width - width) // 2}+{area_y + (area_height - height) // 2}")

    # title bar and borders are added outside width and height: measure them and center the whole window
    window.deiconify()
    window.update()
    set_dark_title_bar(window, caption_color)
    border = window.winfo_rootx() - window.winfo_x()
    title_bar = window.winfo_rooty() - window.winfo_y()
    outer_width = width + 2 * border
    outer_height = height + title_bar + border
    x = area_x + (area_width - outer_width) // 2
    y = area_y + (area_height - outer_height) // 2
    window.geometry(f"+{x}+{y}")
    # hide and show again, so Windows 10 redraws the title bar with the dark colors
    window.withdraw()
    window.deiconify()
