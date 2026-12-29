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

# ---------- stage 2: top bar, two-item menu, smart "+" dialog ----------
PKG = DRAWER.parent  # .../ui/main

edit(PKG / "MainContract.kt", "    data object ImportQRcode : MainAction\n",
     "    data class DrmetiAdd(val text: String, val name: String) : MainAction\n"
     "    data object ImportQRcode : MainAction\n")

vm = PKG / "MainViewModel.kt"
edit(vm, "            is MainAction.ImportBatchConfig -> importBatchConfig(action.configText)\n",
     "            is MainAction.ImportBatchConfig -> importBatchConfig(action.configText)\n"
     "            is MainAction.DrmetiAdd -> drmetiAdd(action.text.trim(), action.name.trim())\n")
edit(vm, "    private fun importConfigViaSub(subId: String) {\n", '''    private fun drmetiAdd(text: String, name: String) {
        if (!text.startsWith("https://", ignoreCase = true)) {
            importBatchConfig(text)
            return
        }
        launchLoading {
            withContext(ioDispatcher) {
                try {
                    val manager = com.v2ray.ang.handler.MmkvManager
                    val subs = manager.decodeSubscriptions()
                    val old = subs.firstOrNull { it.subscription.url == text }
                    var number = 1
                    while (subs.any { it.subscription.remarks == "دکتر$number" }) number++
                    val guid = old?.guid ?: java.util.UUID.randomUUID().toString().replace("-", "")
                    val item = old?.subscription ?: com.v2ray.ang.dto.entities.SubscriptionItem(
                        remarks = name.ifEmpty { "دکتر$number" },
                        url = text,
                        autoUpdate = true,
                        updateInterval = 120
                    )
                    manager.encodeSubscription(guid, item)
                    val result = dataSource.updateConfigViaSub(SubscriptionCache(guid, item))
                    dataSource.syncSubscriptions()
                    setupGroupTab(forceRefresh = true)
                    if (result.successCount > 0) toast("اشتراک اضافه و به‌روز شد")
                    else toast("اشتراک ذخیره شد ولی به‌روز نشد")
                } catch (cancelled: CancellationException) {
                    throw cancelled
                } catch (e: Exception) {
                    LogUtil.e(AppConfig.TAG, "DR.Meti add failed", e)
                    toastError(R.string.toast_failure)
                }
            }
        }
    }

    private fun importConfigViaSub(subId: String) {
''')

top = PKG / "MainTopBar.kt"
text = top.read_text(encoding="utf-8")
new_add = '''Box(modifier = Modifier.wrapContentSize(Alignment.TopEnd)) {
                IconButton(onClick = { showImportMenu = true }) {
                    Icon(painterResource(R.drawable.ic_add_24dp), contentDescription = stringResource(R.string.acc_add))
                }
                if (showImportMenu) {
                    DrmetiAddDialog(
                        onDismiss = { showImportMenu = false },
                        onAction = { action ->
                            showImportMenu = false
                            onAction(action)
                        }
                    )
                }
            }
            '''
text, n = re.subn(r"if \(!showSearch\) \{\s*IconButton\(onClick = \{ onSearchToggle\(true\) \}\).*?(?=Box\(modifier = Modifier\.wrapContentSize\(Alignment\.TopEnd\)\) \{\s*IconButton\(onClick = \{ showMenu)",
                  lambda m: new_add, text, flags=re.S)
if n != 1:
    raise SystemExit("DRMETI: top bar not found")
top.write_text(text, encoding="utf-8")

menu = PKG / "MainImportMenu.kt"
text = menu.read_text(encoding="utf-8")
text, n = re.subn(r"fun MoreMenuContent\(onSelected: \(MainMoreMenuAction\) -> Unit\) = AppDropdownMenuItems\(.*?\n\)",
    lambda m: '''fun MoreMenuContent(onSelected: (MainMoreMenuAction) -> Unit) = AppDropdownMenuItems(
    items = listOf(MainMoreMenuAction.UpdateSubscriptions, MainMoreMenuAction.TestAllRealPing,
        MainMoreMenuAction.SortByTestResults),
    labelRes = {
        when (it) {
            MainMoreMenuAction.UpdateSubscriptions -> R.string.drmeti_update_link
            MainMoreMenuAction.TestAllRealPing -> R.string.drmeti_show_ping
            else -> R.string.drmeti_sort_ping
        }
    },
    onSelected = onSelected
)''', text, flags=re.S)
if n != 1:
    raise SystemExit("DRMETI: more menu not found")
menu.write_text(text, encoding="utf-8")

edit(RES / "values/strings.xml", "</resources>",
     '    <string name="drmeti_update_link" translatable="false">به‌روزرسانی لینک</string>\n'
     '    <string name="drmeti_show_ping" translatable="false">نمایش پینگ کانفیگ‌ها</string>\n'
     '    <string name="drmeti_sort_ping" translatable="false">مرتب کردن به ترتیب پینگ</string>\n'
     '</resources>')

(PKG / "DrmetiAddDialog.kt").write_text('''package com.v2ray.ang.ui.main

import android.content.ClipboardManager
import android.content.Context
import android.os.Build
import android.view.WindowManager
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogWindowProvider

private val CONFIG_LINE = Regex("^(vmess|vless|trojan|ss|socks|wireguard|hysteria2|hy2)://.+", RegexOption.IGNORE_CASE)

@Composable
fun DrmetiAddDialog(onDismiss: () -> Unit, onAction: (MainAction) -> Unit) {
    var input by remember { mutableStateOf("") }
    var name by remember { mutableStateOf("") }
    val context = LocalContext.current

    val value = input.trim()
    val lines = value.lines().map { it.trim() }.filter { it.isNotEmpty() }
    val isSub = lines.size == 1 && value.startsWith("https://", ignoreCase = true)
    val isConfig = lines.isNotEmpty() && (value.startsWith("{") || lines.all { CONFIG_LINE.matches(it) })

    Dialog(onDismissRequest = onDismiss) {
        val view = LocalView.current
        SideEffect {
            val window = (view.parent as? DialogWindowProvider)?.window
            if (window != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                window.addFlags(WindowManager.LayoutParams.FLAG_BLUR_BEHIND)
                window.attributes = window.attributes.apply { blurBehindRadius = 40 }
            }
        }
        Surface(shape = RoundedCornerShape(22.dp), color = MaterialTheme.colorScheme.surface) {
            Column(
                modifier = Modifier.padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text("اشتراک یا کانفیگ خود را وارد کنید")
                OutlinedTextField(
                    value = input,
                    onValueChange = { input = it },
                    modifier = Modifier.fillMaxWidth(),
                    maxLines = 4
                )
                Row {
                    TextButton(onClick = {
                        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        input = clipboard.primaryClip?.getItemAt(0)?.text?.toString().orEmpty()
                    }) { Text("چسباندن") }
                    TextButton(onClick = { onAction(MainAction.ImportQRcode) }) { Text("اسکن QR") }
                }
                if (isSub) {
                    OutlinedTextField(
                        value = name,
                        onValueChange = { name = it },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("نام اشتراک خود را به دلخواه اضافه کنید") },
                        singleLine = true
                    )
                }
                if (value.isNotEmpty() && !isSub && !isConfig) {
                    Text("لینک نامعتبر است", color = MaterialTheme.colorScheme.error)
                }
                Button(
                    onClick = { onAction(MainAction.DrmetiAdd(value, name)) },
                    enabled = isSub || isConfig,
                    modifier = Modifier.fillMaxWidth(),
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF15803D), contentColor = Color.White)
                ) { Text("اضافه کردن") }
            }
        }
    }
}
''', encoding="utf-8")
print("DRMETI: stage 2 applied")

# ---------- stage 2b: the look from the mockup ----------
theme = next((MAIN / "java").rglob("compose/Theme.kt"))
colors = {"primary": "4D8BFF", "onPrimary": "FFFFFF", "primaryContainer": "1E3F8F", "onPrimaryContainer": "FFFFFF",
          "background": "030A1F", "onBackground": "FFFFFF", "surface": "030A1F", "onSurface": "FFFFFF",
          "surfaceContainerLowest": "030A1F", "surfaceContainerLow": "0B1736", "surfaceContainer": "0C1A3D",
          "surfaceContainerHigh": "0E1E47", "surfaceContainerHighest": "122659",
          "surfaceVariant": "0E1E47", "onSurfaceVariant": "CFE0FF", "outline": "3B63B8", "outlineVariant": "2B4A8F"}
text = theme.read_text(encoding="utf-8")
start = text.index("private val DarkColor = darkColorScheme(")
end = text.index("// Semantic Colors")
block = text[start:end]
for key, value in colors.items():
    block, n = re.subn(rf"(\n    {key} = Color\()0xFF[0-9A-Fa-f]{{6}}\)", rf"\g<1>0xFF{value})", block)
    if n != 1:
        raise SystemExit(f"DRMETI: color {key} not found")
text = text[:start] + block + text[end:]
text, n = re.subn(r"fun resolveDarkTheme\(\): Boolean \{.*?\n\}", "fun resolveDarkTheme(): Boolean = true", text, flags=re.S)
if n != 1:
    raise SystemExit("DRMETI: theme mode not found")
text, n = re.subn(r"dynamicColor && Build\.VERSION\.SDK_INT", "false && dynamicColor && Build.VERSION.SDK_INT", text)
if n != 1:
    raise SystemExit("DRMETI: dynamic color not found")
theme.write_text(text, encoding="utf-8")

pager = PKG / "MainServerPager.kt"
edit(pager, "        ItemDivider()\n    }\n}\n\n@Composable\nprivate fun ServerListItem(",
     "    }\n}\n\n@Composable\nprivate fun ServerListItem(")
edit(pager, '''    Row(
        modifier = Modifier
            .fillMaxWidth()
            .height(IntrinsicSize.Min)
            .semantics {''', '''    val connected = isSelected && DrmetiState.running
    val cardShape = androidx.compose.foundation.shape.RoundedCornerShape(18.dp)
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 6.dp)
            .clip(cardShape)
            .background(if (connected) Color(0xFF0B2B2A) else Color(0xFF0C1A3D))
            .border(
                if (isSelected) 2.dp else 1.dp,
                if (connected) Color(0xFF22C55E) else if (isSelected) Color(0xFF4D8BFF) else Color(0xFF2B4A8F),
                cardShape
            )
            .height(IntrinsicSize.Min)
            .semantics {''')
edit(pager, "Text(row.remarks, Modifier.weight(1f),",
     'Text(if (connected) "✅ " + row.remarks else row.remarks, Modifier.weight(1f),')
text = pager.read_text(encoding="utf-8")
for imp in ["androidx.compose.foundation.border", "androidx.compose.ui.graphics.Color"]:
    if f"import {imp}\n" not in text:
        text = text.replace("import androidx.compose.foundation.background\n",
                            f"import androidx.compose.foundation.background\nimport {imp}\n", 1)
pager.write_text(text, encoding="utf-8")

(PKG / "MainBottomBar.kt").write_text('''package com.v2ray.ang.ui.main

import android.widget.Toast
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import com.v2ray.ang.R

object DrmetiState {
    var running by mutableStateOf(false)
}

@Composable
fun MainBottomBar(
    displayText: String,
    isRunning: Boolean,
    isDarkTheme: Boolean,
    onAction: (MainAction) -> Unit
) {
    val context = LocalContext.current
    SideEffect { DrmetiState.running = isRunning }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.background)
            .windowInsetsPadding(WindowInsets.navigationBars)
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        DrmetiButton("بزار دکتر وصلت کنه", isRunning) {
            Toast.makeText(context, "دکتر به‌زودی فعال می‌شود", Toast.LENGTH_SHORT).show()
        }
        DrmetiButton("خودم وصل میشوم", isRunning) { onAction(MainAction.ToggleService) }
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .clickable { onAction(MainAction.TestCurrentServer) },
            shape = RoundedCornerShape(16.dp),
            color = MaterialTheme.colorScheme.surfaceContainer,
            border = BorderStroke(1.dp, if (isRunning) Color(0xFF22C55E) else Color(0xFFA9486E))
        ) {
            Text(displayText, Modifier.padding(horizontal = 16.dp, vertical = 12.dp))
        }
    }
}

@Composable
private fun DrmetiButton(label: String, isRunning: Boolean, onClick: () -> Unit) {
    val accent = if (isRunning) Color(0xFF22C55E) else Color(0xFFFF2D45)
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .height(64.dp)
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(22.dp),
        color = if (isRunning) Color(0xFF06231A) else Color(0xFF2A0814),
        contentColor = Color.White,
        border = BorderStroke(2.dp, accent)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 16.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(label, Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
            Icon(
                painterResource(if (isRunning) R.drawable.ic_stop_24dp else R.drawable.ic_play_24dp),
                contentDescription = null,
                modifier = Modifier.size(32.dp),
                tint = accent
            )
        }
    }
}
''', encoding="utf-8")
print("DRMETI: stage 2b applied")
