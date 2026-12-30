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

# ---------- stage 3: silent subscription updates (every 2 hours and on every entry) ----------
edit(vm, "    private fun importConfigViaSub(subId: String) {\n", '''    private var drmetiLastRefresh = 0L

    fun drmetiRefresh() {
        val now = System.currentTimeMillis()
        if (now - drmetiLastRefresh < 60_000L) return
        drmetiLastRefresh = now
        viewModelScope.launch(ioDispatcher) {
            try {
                val manager = com.v2ray.ang.handler.MmkvManager
                var changed = false
                manager.decodeSubscriptions().forEach { sub ->
                    val item = sub.subscription
                    if (!item.enabled || item.url.isEmpty()) return@forEach
                    if (!item.autoUpdate || item.updateInterval != 120L) {
                        item.autoUpdate = true
                        item.updateInterval = 120L
                        manager.encodeSubscription(sub.guid, item)
                        com.v2ray.ang.handler.SubscriptionUpdater.syncOne(subId = sub.guid)
                    }
                    val result = dataSource.updateConfigViaSub(sub)
                    if (result.configCount > 0) changed = true
                }
                dataSource.syncSubscriptions()
                if (changed) {
                    setupGroupTab(forceRefresh = true)
                    refreshSelectedGuid()
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (e: Exception) {
                LogUtil.e(AppConfig.TAG, "DR.Meti silent update failed", e)
            }
        }
    }

    private fun importConfigViaSub(subId: String) {
''')
edit(ACTIVITY, "    override fun onCreate(savedInstanceState: Bundle?) {\n",
     "    override fun onResume() {\n"
     "        super.onResume()\n"
     "        mainViewModel.drmetiRefresh()\n"
     "    }\n\n"
     "    override fun onCreate(savedInstanceState: Bundle?) {\n")
print("DRMETI: stage 3 applied")

# ---------- stage 4: the "doctor" button ----------
edit(PKG / "MainScreen.kt", "                MainBottomBar(\n",
     "                DrmetiState.group = uiState.selectedGroupId\n                MainBottomBar(\n")
bar = PKG / "MainBottomBar.kt"
edit(bar, "    var running by mutableStateOf(false)\n",
     "    var running by mutableStateOf(false)\n    var group = \"\"\n")
edit(bar, "    SideEffect { DrmetiState.running = isRunning }\n",
     "    SideEffect { DrmetiState.running = isRunning }\n"
     "    val scope = rememberCoroutineScope()\n"
     "    var step by remember { mutableStateOf(\"\") }\n"
     "    var busy by remember { mutableStateOf(false) }\n")
edit(bar, '''        DrmetiButton("بزار دکتر وصلت کنه", isRunning) {
            Toast.makeText(context, "دکتر به‌زودی فعال می‌شود", Toast.LENGTH_SHORT).show()
        }
        DrmetiButton("خودم وصل میشوم", isRunning) { onAction(MainAction.ToggleService) }
''', '''        DrmetiButton("بزار دکتر وصلت کنه", isRunning && !busy) {
            if (busy) return@DrmetiButton
            if (isRunning) {
                step = ""
                onAction(MainAction.ToggleService)
            } else {
                busy = true
                scope.launch {
                    try {
                        step = runDoctor(context, onAction) { step = it }
                    } catch (cancelled: CancellationException) {
                        throw cancelled
                    } catch (e: Exception) {
                        LogUtil.e(AppConfig.TAG, "DR.Meti doctor failed", e)
                        step = "خطا رخ داد، دوباره امتحان کنید"
                    } finally {
                        busy = false
                    }
                }
            }
        }
        if (busy) LinearProgressIndicator(Modifier.fillMaxWidth(), color = Color(0xFFFF2D45))
        if (step.isNotEmpty()) Text(step, style = MaterialTheme.typography.bodySmall)
        DrmetiButton("خودم وصل میشوم", isRunning && !busy) {
            if (!busy) {
                step = ""
                onAction(MainAction.ToggleService)
            }
        }
''')
imports = """import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import com.v2ray.ang.AppConfig
import com.v2ray.ang.core.CoreConfigManager
import com.v2ray.ang.core.CoreNativeManager
import com.v2ray.ang.dto.entities.SubscriptionCache
import com.v2ray.ang.handler.AngConfigManager
import com.v2ray.ang.handler.MmkvManager
import com.v2ray.ang.handler.SettingsManager
import com.v2ray.ang.util.LogUtil
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
"""
text = bar.read_text(encoding="utf-8").replace("import android.widget.Toast\n",
    "import android.content.Context\nimport android.widget.Toast\n" + imports, 1)
text += '''
private fun toast(context: Context, message: String) =
    Toast.makeText(context, message, Toast.LENGTH_LONG).show()

private fun servers(group: String): List<String> =
    if (group.isEmpty()) MmkvManager.decodeAllServerList() else MmkvManager.decodeServerList(group)

/** Real delay of one config in ms, or -1 when it fails. Also saved so the list shows it. */
private fun delayOf(context: Context, guid: String): Long {
    val config = CoreConfigManager.getV2rayConfig4Speedtest(context, guid)
    val result = if (config.status) {
        CoreNativeManager.measureOutboundDelay(config.content, SettingsManager.getDelayTestUrl())
    } else -1L
    MmkvManager.encodeServerTestDelayMillis(guid, result)
    return result
}

private suspend fun pingAll(context: Context, guids: List<String>): List<Pair<String, Long>> =
    withContext(Dispatchers.IO) {
        CoreNativeManager.initCoreEnv(context.applicationContext)
        val limit = Semaphore(6)
        coroutineScope {
            guids.map { guid -> async { limit.withPermit { guid to delayOf(context, guid) } } }.awaitAll()
        }
    }

private suspend fun updateSubs(group: String): Boolean = withContext(Dispatchers.IO) {
    val subs = MmkvManager.decodeSubscriptions()
        .filter { (group.isEmpty() || it.guid == group) && it.subscription.enabled && it.subscription.url.isNotEmpty() }
    subs.map { AngConfigManager.updateConfigViaSub(SubscriptionCache(it.guid, it.subscription)).successCount > 0 }
        .all { it }
}

private suspend fun waitRunning(expected: Boolean): Boolean {
    repeat(60) {
        if (DrmetiState.running == expected) return true
        delay(500)
    }
    return false
}

private suspend fun runDoctor(context: Context, onAction: (MainAction) -> Unit, show: (String) -> Unit): String {
    val group = DrmetiState.group

    show("آپدیت لینک…")
    var updated = false
    var attempt = 0
    while (!updated && attempt < 3) {
        updated = updateSubs(group)
        attempt++
        if (!updated) delay(1500)
    }
    onAction(MainAction.RefreshGroups)

    show("پینگ کانفیگ‌ها…")
    var first = pingAll(context, servers(group))

    if (!updated) {
        // connect for a moment, update through the tunnel, disconnect
        val helper = first.filter { it.second > 0 }.minByOrNull { it.second }
        if (helper != null) {
            show("آپدیت لینک…")
            onAction(MainAction.SelectServer(helper.first))
            delay(300)
            onAction(MainAction.ToggleService)
            if (waitRunning(true)) {
                delay(2000)
                updated = updateSubs(group)
                onAction(MainAction.ToggleService)
                waitRunning(false)
            }
        }
        if (updated) {
            onAction(MainAction.RefreshGroups)
            show("پینگ کانفیگ‌ها…")
            first = pingAll(context, servers(group))
        } else {
            toast(context, "لینک آپدیت نشد، بدون آپدیت پیش می‌رویم")
        }
    }

    if (first.isEmpty()) return "هیچ کانفیگی وجود ندارد"
    if (first.count { it.second <= 0 || it.second >= 600 } * 2 > first.size) {
        toast(context, "اینترنت شما ضعیف است")
    }
    val alive = first.filter { it.second > 0 }.sortedBy { it.second }
    if (alive.isEmpty()) return "هیچ کانفیگی جواب نداد"

    show("در حال یافتن بهترین کانفیگ…")
    val candidates = alive.filter { it.second < 250 }.ifEmpty { alive }.take(6)
    val rounds = mutableMapOf<String, MutableList<Long>>()
    repeat(4) {
        pingAll(context, candidates.map { it.first }).forEach { (guid, ms) ->
            rounds.getOrPut(guid) { mutableListOf() }.add(ms)
        }
    }
    // a failed retest removes the config; lower average plus lower spread wins
    val best = rounds.filterValues { list -> list.all { it > 0 } }
        .minByOrNull { (_, list) -> list.average() + (list.max() - list.min()) }
    val guid = best?.key ?: alive.first().first
    val ms = best?.value?.average()?.toLong() ?: alive.first().second
    MmkvManager.encodeServerTestDelayMillis(guid, ms)
    val name = MmkvManager.decodeServerConfig(guid)?.remarks.orEmpty()

    onAction(MainAction.RefreshGroups)
    onAction(MainAction.SelectServer(guid))
    delay(500)
    onAction(MainAction.ToggleService)
    return if (waitRunning(true)) "متصل به $name — پینگ: $ms" else "اتصال برقرار نشد"
}
'''
bar.write_text(text, encoding="utf-8")
print("DRMETI: stage 4 applied")

# ---------- stage 5: smart server switching (in the VPN process) + subscription warning ----------
CORE = next((MAIN / "java").rglob("CoreServiceManager.kt"))
edit(CORE, "    private fun reloadCore(): Boolean {", "    internal fun reloadCore(): Boolean {")
edit(CORE, "        NotificationManager.startSpeedNotification()\n        LogUtil.i(AppConfig.TAG, \"StartCore-Manager: Core started successfully\")\n",
     "        NotificationManager.startSpeedNotification()\n"
     "        DrmetiWatch.start(service) {\n"
     "            if (isRunning() && !isReloading) runCatching { coreController.measureDelay(SettingsManager.getDelayTestUrl()) }.getOrDefault(-1L)\n"
     "            else 0L\n"
     "        }\n"
     "        LogUtil.i(AppConfig.TAG, \"StartCore-Manager: Core started successfully\")\n")
edit(CORE, "        connectionTestScope.coroutineContext.cancelChildren()\n        val service = getService() ?: return false\n",
     "        DrmetiWatch.stop()\n"
     "        connectionTestScope.coroutineContext.cancelChildren()\n        val service = getService() ?: return false\n")

(CORE.parent / "DrmetiWatch.kt").write_text('''package com.v2ray.ang.core

import android.app.Service
import android.net.TrafficStats
import android.os.Process
import android.widget.Toast
import com.v2ray.ang.AppConfig
import com.v2ray.ang.handler.MmkvManager
import com.v2ray.ang.handler.SettingsManager
import com.v2ray.ang.handler.SpeedtestManager
import com.v2ray.ang.util.LogUtil
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Switches away from a dead server while the doctor mode is connected. */
object DrmetiWatch {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var job: Job? = null

    @Synchronized
    fun start(service: Service, measure: () -> Long) {
        // a reload caused by a switch must not restart the loop
        if (job?.isActive == true) return
        job = scope.launch {
            var failures = 0
            var lastRx = TrafficStats.getUidRxBytes(Process.myUid())
            while (isActive) {
                delay(if (failures == 0) 45_000L else 10_000L)
                try {
                    val rx = TrafficStats.getUidRxBytes(Process.myUid())
                    val received = rx - lastRx
                    lastRx = rx
                    if (!MmkvManager.decodeSettingsBool("drmeti_auto_switch") ||
                        !MmkvManager.decodeSettingsBool("drmeti_doctor_mode") ||
                        received > 50_000L  // data is arriving, the connection is fine
                    ) {
                        failures = 0
                        continue
                    }
                    if (measure() >= 0) {
                        failures = 0
                        continue
                    }
                    if (++failures < 3) continue
                    failures = 0

                    if (SpeedtestManager.socketConnectTime("www.aparat.com", 443, 4000) < 0) {
                        notify(service, "اینترنت شما مشکل دارد")
                        continue
                    }
                    val current = MmkvManager.getSelectServer()
                    var best: String? = null
                    var bestMs = Long.MAX_VALUE
                    MmkvManager.decodeSettingsString("drmeti_candidates").orEmpty()
                        .split(",").filter { it.isNotEmpty() && it != current }
                        .forEach { guid ->
                            val config = CoreConfigManager.getV2rayConfig4Speedtest(service, guid)
                            if (config.status) {
                                val ms = CoreNativeManager.measureOutboundDelay(config.content, SettingsManager.getDelayTestUrl())
                                if (ms in 1 until bestMs) {
                                    best = guid
                                    bestMs = ms
                                }
                            }
                        }
                    ensureActive()
                    val target = best
                    if (target == null) {
                        notify(service, "سرور دیگری جواب نداد")
                    } else {
                        MmkvManager.setSelectServer(target)
                        CoreServiceManager.reloadCore()
                        notify(service, "سرور عوض شد")
                    }
                    delay(180_000L)
                    lastRx = TrafficStats.getUidRxBytes(Process.myUid())
                } catch (cancelled: kotlinx.coroutines.CancellationException) {
                    throw cancelled
                } catch (e: Exception) {
                    LogUtil.e(AppConfig.TAG, "DR.Meti watch failed", e)
                }
            }
        }
    }

    @Synchronized
    fun stop() {
        job?.cancel()
        job = null
    }

    private suspend fun notify(service: Service, message: String) = withContext(Dispatchers.Main) {
        Toast.makeText(service, message, Toast.LENGTH_LONG).show()
    }
}
''', encoding="utf-8")

# follow a server change made in the background
edit(vm, "    fun drmetiRefresh() {\n", "    fun drmetiRefresh() {\n        refreshSelectedGuid()\n")

edit(bar, "    val context = LocalContext.current\n", '''    val context = LocalContext.current
    var autoSwitch by remember { mutableStateOf(MmkvManager.decodeSettingsBool("drmeti_auto_switch")) }
    var warning by remember { mutableStateOf("") }
    LaunchedEffect(Unit) {
        while (true) {
            delay(8000)
            val text = subscriptionWarning()
            if (text.isNotEmpty()) {
                warning = text
                delay(8000)
                warning = ""
            }
        }
    }
''')
edit(bar, '        DrmetiButton("بزار دکتر وصلت کنه", isRunning && !busy) {\n', '''        if (warning.isNotEmpty()) {
            Surface(
                modifier = Modifier
                    .align(Alignment.End)
                    .clickable { Utils.openUri(context, "https://t.me/drmetii") },
                shape = RoundedCornerShape(12.dp),
                color = Color(0xFF3B2A06),
                contentColor = Color(0xFFFFD97A)
            ) {
                Text(warning, Modifier.padding(horizontal = 10.dp, vertical = 6.dp), style = MaterialTheme.typography.bodySmall)
            }
        }
        DrmetiButton("بزار دکتر وصلت کنه", isRunning && !busy) {
''')
# manual connection leaves doctor mode
edit(bar, '''            if (!busy) {
                step = ""
''', '''            if (!busy) {
                step = ""
                MmkvManager.encodeSettings("drmeti_doctor_mode", false)
''')
edit(bar, '        Surface(\n            modifier = Modifier\n                .fillMaxWidth()\n                .clickable { onAction(MainAction.TestCurrentServer) },', '''        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text("تعویض خودکار سرور ضعیف", Modifier.weight(1f), style = MaterialTheme.typography.bodySmall)
            Switch(
                checked = autoSwitch,
                onCheckedChange = {
                    autoSwitch = it
                    MmkvManager.encodeSettings("drmeti_auto_switch", it)
                }
            )
        }
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .clickable { onAction(MainAction.TestCurrentServer) },''')
edit(bar, '    val group = DrmetiState.group\n',
     '    val group = DrmetiState.group\n    MmkvManager.encodeSettings("drmeti_doctor_mode", false)\n')
edit(bar, '    onAction(MainAction.ToggleService)\n    return if (waitRunning(true))', '''    val backups = rounds.filterValues { list -> list.all { it > 0 } }.keys
    MmkvManager.encodeSettings("drmeti_candidates", backups.joinToString(","))
    MmkvManager.encodeSettings("drmeti_doctor_mode", true)
    onAction(MainAction.ToggleService)
    return if (waitRunning(true))''')
text = bar.read_text(encoding="utf-8")
text = text.replace("import androidx.compose.material3.LinearProgressIndicator\n",
    "import androidx.compose.material3.LinearProgressIndicator\nimport androidx.compose.material3.Switch\n"
    "import androidx.compose.runtime.LaunchedEffect\nimport com.v2ray.ang.util.Utils\n", 1)
text += '''
/** At most once a day: 10% of traffic or 3 days left on a subscription. */
private fun subscriptionWarning(): String {
    val now = System.currentTimeMillis() / 1000
    val today = (now / 86400).toString()
    if (MmkvManager.decodeSettingsString("drmeti_warn_day") == today) return ""
    for (sub in MmkvManager.decodeSubscriptions()) {
        val info = sub.subscription.usageInfo ?: continue
        val lowData = info.total > 0 && info.total - info.upload - info.download <= info.total / 10
        val lowTime = info.expire > 0 && info.expire - now <= 3 * 86400
        if (lowData || lowTime) {
            MmkvManager.encodeSettings("drmeti_warn_day", today)
            val what = if (lowData) "حجم" else "زمان"
            return "⚠ $what «${sub.subscription.remarks}» رو به پایان است"
        }
    }
    return ""
}
'''
bar.write_text(text, encoding="utf-8")
print("DRMETI: stage 5 applied")

# ---------- stage 6: "a new version is ready" notice ----------
DRMETI_VERSION = 1   # raise by 1 before building every new release
VERSION_URL = "https://raw.githubusercontent.com/elx5680/v2rayNG/drmeti/drmeti_version.json"

edit(bar, "    LaunchedEffect(Unit) {\n", '''    var updateLink by remember { mutableStateOf("") }
    LaunchedEffect(Unit) {
        while (updateLink.isEmpty()) {
            delay(5000)
            updateLink = newVersionLink()
            if (updateLink.isEmpty()) delay(600_000)
        }
    }
    LaunchedEffect(Unit) {
''')
edit(bar, "        if (warning.isNotEmpty()) {\n", '''        if (updateLink.isNotEmpty()) {
            Surface(
                modifier = Modifier
                    .align(Alignment.End)
                    .clickable { Utils.openUri(context, updateLink) },
                shape = RoundedCornerShape(12.dp),
                color = Color(0xFF0E2A5C),
                contentColor = Color(0xFFCFE0FF)
            ) {
                Text("⬆ نسخه‌ی جدید آماده است", Modifier.padding(horizontal = 10.dp, vertical = 6.dp), style = MaterialTheme.typography.bodySmall)
            }
        }
        if (warning.isNotEmpty()) {
''')
text = bar.read_text(encoding="utf-8")
text += '''
/** Returns the download link when the published version is newer than this build, else "". */
private suspend fun newVersionLink(): String = withContext(Dispatchers.IO) {
    fun read(proxy: java.net.Proxy): String? = runCatching {
        val connection = java.net.URL("__URL__").openConnection(proxy) as java.net.HttpURLConnection
        connection.connectTimeout = 5000
        connection.readTimeout = 5000
        try {
            connection.inputStream.bufferedReader().use { it.readText() }
        } finally {
            connection.disconnect()
        }
    }.getOrNull()

    val body = read(java.net.Proxy.NO_PROXY)
        ?: if (DrmetiState.running) read(java.net.Proxy(java.net.Proxy.Type.HTTP,
            java.net.InetSocketAddress("127.0.0.1", SettingsManager.getHttpPort()))) else null
    runCatching {
        val json = org.json.JSONObject(body!!)
        if (json.getInt("version") > __VERSION__) {
            json.getString("link").takeIf { it.startsWith("https://t.me/") }.orEmpty()
        } else ""
    }.getOrDefault("")
}
'''.replace("__URL__", VERSION_URL).replace("__VERSION__", str(DRMETI_VERSION))
bar.write_text(text, encoding="utf-8")
print("DRMETI: stage 6 applied")

# ---------- open t.me links straight in Telegram (browser only as fallback) ----------
utils = next((MAIN / "java").rglob("Utils.kt"))
edit(utils, "            val uri = uriString.toUri()\n            context.startActivity(Intent(Intent.ACTION_VIEW, uri))\n",
     '''            val uri = uriString.toUri()
            val path = uri.pathSegments
            if (uri.host == "t.me" && path.isNotEmpty()) {
                val post = path.getOrNull(1)?.let { "&post=$it" }.orEmpty()
                try {
                    context.startActivity(Intent(Intent.ACTION_VIEW, "tg://resolve?domain=${path[0]}$post".toUri()))
                    return
                } catch (e: android.content.ActivityNotFoundException) {
                    LogUtil.w(AppConfig.TAG, "No Telegram app, using the browser")
                }
            }
            context.startActivity(Intent(Intent.ACTION_VIEW, uri))
''')
print("DRMETI: telegram links applied")
