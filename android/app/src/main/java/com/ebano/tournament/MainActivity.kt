package com.ebano.tournament

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.TextView
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import java.io.FileOutputStream

class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var aviso: TextView
    private val puerto = 8080

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val raiz = FrameLayout(this)
        web = WebView(this)
        aviso = TextView(this).apply {
            text = "Preparando ÉbanoTournament…"
            textSize = 17f
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.parseColor("#16241d"))
            gravity = Gravity.CENTER
        }
        raiz.addView(web, FrameLayout.LayoutParams(-1, -1))
        raiz.addView(aviso, FrameLayout.LayoutParams(-1, -1))
        setContentView(raiz)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.allowFileAccess = false
        web.webViewClient = WebViewClient()

        Thread {
            try {
                val res = File(filesDir, "res")
                val marca = File(res, ".version")
                val version = packageManager.getPackageInfo(packageName, 0).versionName ?: "0"
                if (!File(res, "templates").exists() || !marca.exists() || marca.readText() != version) {
                    // primera vez o app actualizada: refrescar plantillas y estáticos
                    res.deleteRecursively()
                    copiar("etournament/templates", File(res, "templates"))
                    copiar("etournament/static", File(res, "static"))
                    marca.writeText(version)
                }
                val datos = File(filesDir, "datos")
                if (!datos.exists()) datos.mkdirs()
                val bbp = File(applicationInfo.nativeLibraryDir, "libbbpPairings.so")
                if (bbp.exists()) bbp.setExecutable(true, false)
                if (!Python.isStarted()) Python.start(AndroidPlatform(this))
                val r = Python.getInstance().getModule("ebano_android")
                    .callAttr("arrancar", puerto, res.absolutePath, datos.absolutePath,
                        if (bbp.exists()) bbp.absolutePath else "").toString()
                runOnUiThread {
                    if (r == "ok") {
                        web.loadUrl("http://127.0.0.1:$puerto/admin")
                        aviso.visibility = View.GONE
                    } else {
                        aviso.text = "No se pudo arrancar el servidor:\n$r"
                    }
                }
            } catch (e: Throwable) {
                runOnUiThread { aviso.text = "Error al arrancar:\n" + (e.message ?: e.toString()) }
            }
        }.start()
    }

    private fun copiar(assetDir: String, destino: File) {
        val hijos = assets.list(assetDir) ?: return
        if (hijos.isEmpty()) {
            destino.parentFile?.mkdirs()
            assets.open(assetDir).use { e -> FileOutputStream(destino).use { s -> e.copyTo(s) } }
            return
        }
        destino.mkdirs()
        for (h in hijos) copiar("$assetDir/$h", File(destino, h))
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (::web.isInitialized && web.canGoBack()) web.goBack() else super.onBackPressed()
    }
}
