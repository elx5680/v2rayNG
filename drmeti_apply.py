# DR.Meti-vpn — stage 1: name, icon, app id, drawer. Run from the repository root.
import pathlib, re
from PIL import Image, ImageDraw, ImageFilter

APP = pathlib.Path("V2rayNG/app")
MAIN = APP / "src/main"
RES = MAIN / "res"
DRAWER = next((MAIN / "java").rglob("MainDrawer.kt"))
ACTIVITY = next(p for p in (MAIN / "java").rglob("MainActivity.kt") if "tv" not in p.parts)

def edit(path, old, new, count=1):
    text = path.read_text(encoding="utf-8")
    if text.count(old) < 1:
        raise SystemExit(f"DRMETI: not found in {path}: {old!r}")
    path.write_text(text.replace(old, new, count), encoding="utf-8")

# app id (must keep the com.v2ray.ang prefix, the app checks it)
edit(APP / "build.gradle.kts", 'applicationId = "com.v2ray.ang"', 'applicationId = "com.v2ray.ang.drmeti"')
edit(RES / "xml/shortcuts.xml", 'android:targetPackage="com.v2ray.ang"', 'android:targetPackage="com.v2ray.ang.drmeti"', -1)

# name
for f in RES.glob("values*/strings.xml"):
    f.write_text(re.sub(r'(<string name="app_name"[^>]*>)[^<]*(</string>)', r'\g<1>DR.Meti-vpn\g<2>',
                        f.read_text(encoding="utf-8")), encoding="utf-8")

# drawer
links = [("Channel", "ic_promotion_24dp", "drmeti_channel", "کانال تلگرام", "https://t.me/dr_metti"),
         ("Buy", "ic_subscriptions_24dp", "drmeti_buy", "خرید و تمدید اشتراک و دریافت تست", "https://t.me/drmetii"),
         ("Support", "ic_about_24dp", "drmeti_support", "پشتیبانی", "https://t.me/dr_mettii"),
         ("Tutorial", "ic_file_24dp", "drmeti_tutorial", "آموزش اتصال", "https://t.me/dr_metti/7")]
extra = "".join(f'    <string name="{k}" translatable="false">{label}</string>\n' for _, _, k, label, _ in links)
edit(RES / "values/strings.xml", "</resources>", extra + "</resources>")

drawer = DRAWER
edit(drawer, "@StringRes val labelRes: Int) {", "@StringRes val labelRes: Int, val url: String? = null) {")
edit(drawer, "About(R.drawable.ic_about_24dp, R.string.title_about)\n",
     "About(R.drawable.ic_about_24dp, R.string.title_about),\n" +
     ",\n".join(f'    {n}(R.drawable.{i}, R.string.{k}, "{u}")' for n, i, k, _, u in links) + "\n")
text = drawer.read_text(encoding="utf-8")
text, n = re.subn(r"(?:internal|private) val drawerItems = primaryDrawerItems \+ listOf\(.*?\n\)",
    "private val drawerItems = primaryDrawerItems + listOf(\n" +
    "".join(f"    MainDestination.{x},\n" for x in ["Channel", "Buy", "Support", "Tutorial"]) +
    "    MainDestination.About\n)", text, flags=re.S)
if n != 1:
    raise SystemExit("DRMETI: drawer list not found")
# the new logo has its own colors, so no white tint
text, n = re.subn(r",\s*colorFilter = if \(isDarkTheme\) \{.*?\} else \{\s*null\s*\}", "", text, flags=re.S)
if n != 1:
    raise SystemExit("DRMETI: logo tint not found")
drawer.write_text(text, encoding="utf-8")

edit(ACTIVITY, "            MainDestination.Promotion -> {\n",
     "            MainDestination.Channel, MainDestination.Buy,\n"
     "            MainDestination.Support, MainDestination.Tutorial -> {\n"
     "                Utils.openUri(this, destination.url!!)\n"
     "                return\n"
     "            }\n"
     "            MainDestination.Promotion -> {\n")

# icons
logo = Image.open("drmeti_icon.png").convert("RGBA")
def circle(size, inner):
    mask = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(mask).ellipse((12, 12, 1012, 1012), fill=255)
    art = logo.resize((1024, 1024))
    art.putalpha(mask.filter(ImageFilter.GaussianBlur(8)))
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    s = round(size * inner)
    canvas.alpha_composite(art.resize((s, s), Image.LANCZOS), ((size - s) // 2,) * 2)
    return canvas

for f in RES.glob("mipmap-*dpi/ic_launcher*.png"):
    size = Image.open(f).size[0]
    if f.stem == "ic_launcher_foreground":
        out = circle(size, 0.68)      # adaptive icon safe zone
    elif f.stem == "ic_launcher_round":
        out = circle(size, 1.0)
    else:
        out = logo.resize((size, size), Image.LANCZOS)
    out.save(f)

edit(RES / "values/ic_launcher_background.xml", "#FFFFFF", "#0A1438")
adaptive = RES / "mipmap-anydpi-v26/ic_launcher.xml"
adaptive.write_text(re.sub(r"\s*<monochrome[^>]*/>", "", adaptive.read_text()))
print("DRMETI: stage 1 applied")
