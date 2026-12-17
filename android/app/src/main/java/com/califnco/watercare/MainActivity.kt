package com.califnco.watercare

import android.annotation.SuppressLint
import android.os.Bundle
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {
    private lateinit var web: WebView
    // Replace with your deployed HTTPS Flask URL before creating a release APK.
    private val appUrl = "https://YOUR-DEPLOYED-APP-URL/"

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.webViewClient = WebViewClient()
        web.webChromeClient = WebChromeClient()
        setContentView(web)
        if (appUrl.contains("YOUR-DEPLOYED")) {
            Toast.makeText(this, "Set your HTTPS app URL in MainActivity.kt first", Toast.LENGTH_LONG).show()
        } else web.loadUrl(appUrl)
    }

    @Deprecated("Deprecated in Android but required for back navigation")
    override fun onBackPressed() {
        if (::web.isInitialized && web.canGoBack()) web.goBack() else super.onBackPressed()
    }
}


