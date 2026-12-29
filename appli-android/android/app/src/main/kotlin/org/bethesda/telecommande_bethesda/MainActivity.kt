package org.bethesda.telecommande_bethesda

import android.view.KeyEvent
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

// Les boutons de volume deviennent Suivant / Précédent pendant que la télécommande est ouverte.
class MainActivity : FlutterActivity() {
    private var canal: MethodChannel? = null
    private var capturer = false

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        canal = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "bethesda/volume").also {
            it.setMethodCallHandler { appel, resultat ->
                if (appel.method == "capturer") {
                    capturer = appel.arguments as Boolean
                    resultat.success(null)
                } else resultat.notImplemented()
            }
        }
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent): Boolean {
        if (capturer && (keyCode == KeyEvent.KEYCODE_VOLUME_DOWN || keyCode == KeyEvent.KEYCODE_VOLUME_UP)) {
            if (event.repeatCount == 0) {
                canal?.invokeMethod("touche", if (keyCode == KeyEvent.KEYCODE_VOLUME_DOWN) "suivant" else "precedent")
            }
            return true
        }
        return super.onKeyDown(keyCode, event)
    }

    override fun onKeyUp(keyCode: Int, event: KeyEvent): Boolean {
        if (capturer && (keyCode == KeyEvent.KEYCODE_VOLUME_DOWN || keyCode == KeyEvent.KEYCODE_VOLUME_UP)) return true
        return super.onKeyUp(keyCode, event)
    }
}
