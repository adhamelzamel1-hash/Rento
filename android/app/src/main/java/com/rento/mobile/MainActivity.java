package com.rento.mobile;

import android.annotation.SuppressLint;
import android.content.ClipData;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import androidx.biometric.BiometricManager;
import androidx.biometric.BiometricPrompt;
import androidx.core.content.ContextCompat;
import androidx.core.content.FileProvider;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import androidx.fragment.app.FragmentActivity;

import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executor;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class MainActivity extends FragmentActivity {
    private static final String TAG = "Rento";
    private static final int PORT = BuildConfig.PORT;
    private static final String PREFS = "rento_lock";
    private static final String KEY_DEVICE = "device_key";

    private WebView web;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private static Thread serverThread;
    private SharedPreferences prefs;
    private BiometricPrompt prompt;
    private ValueCallback<Uri[]> fileCallback;
    private static final int REQ_FILE_CHOOSER = 4701;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);

        // WebView debugging only in debuggable (debug) builds, never release.
        WebView.setWebContentsDebuggingEnabled(
                (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0);
        web = new WebView(this);
        setContentView(web, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        web.setBackgroundColor(0xFF0F1E3D);
        web.setFocusable(true);
        web.setFocusableInTouchMode(true);
        web.requestFocus();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            web.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        }
        getWindow().getAttributes().layoutInDisplayCutoutMode =
                android.view.WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        hideSystemBars();
        ViewCompat.setOnApplyWindowInsetsListener(web, (v, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars()
                    | WindowInsetsCompat.Type.displayCutout());
            Insets ime = insets.getInsets(WindowInsetsCompat.Type.ime());
            ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) v.getLayoutParams();
            lp.setMargins(bars.left, bars.top, bars.right, Math.max(bars.bottom, ime.bottom));
            v.setLayoutParams(lp);
            return insets;
        });

        WebSettings ws = web.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        // Honor the viewport meta width so tablets can scale the UI up.
        ws.setUseWideViewPort(true);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setAllowFileAccess(false);
        ws.setSupportZoom(false);
        ws.setSaveFormData(false);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                String host = uri.getHost() == null ? "" : uri.getHost();
                if ("127.0.0.1".equals(host) || "localhost".equals(host)) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                } catch (Exception e) {
                    Log.w(TAG, "no app for " + uri, e);
                }
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                if (fileCallback != null) {
                    fileCallback.onReceiveValue(null);
                }
                fileCallback = callback;
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                try {
                    startActivityForResult(Intent.createChooser(intent, "Rento"), REQ_FILE_CHOOSER);
                } catch (Exception e) {
                    Log.w(TAG, "file chooser failed", e);
                    fileCallback = null;
                    return false;
                }
                return true;
            }
        });
        web.addJavascriptInterface(new BioBridge(), "RentoBio");
        web.addJavascriptInterface(new AppBridge(), "RentoApp");
        web.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent, String contentDisposition,
                                        String mimeType, long contentLength) {
                downloadAndShare(url, contentDisposition, mimeType);
            }
        });

        File webRoot = new File(getFilesDir(), "web");
        File exportRoot = new File(getFilesDir(), "exports");
        try {
            copyAssetDir("web", webRoot);
        } catch (IOException e) {
            Log.e(TAG, "copying web assets failed", e);
        }

        final String dbPath = new File(getFilesDir(), "rpms.db").getAbsolutePath();

        if (!Python.isStarted()) {
            Python.start(new AndroidPlatform(this));
        }
        if (serverThread == null) {
            serverThread = new Thread(() -> {
                try {
                    Python.getInstance().getModule("mobile_boot")
                            .callAttr("start", dbPath, webRoot.getAbsolutePath(),
                                    exportRoot.getAbsolutePath(), PORT);
                    ui.post(() -> web.loadUrl("http://127.0.0.1:" + PORT + "/"));
                } catch (Throwable t) {
                    Log.e(TAG, "python server failed", t);
                    ui.post(() -> Toast.makeText(this, "Rento engine failed: " + t,
                            Toast.LENGTH_LONG).show());
                }
            }, "rento-server");
            serverThread.start();
        } else {
            web.loadUrl("http://127.0.0.1:" + PORT + "/");
        }
    }

    private void hideSystemBars() {
        WindowInsetsControllerCompat c = WindowCompat.getInsetsController(
                getWindow(), getWindow().getDecorView());
        c.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        c.hide(WindowInsetsCompat.Type.systemBars());
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemBars();
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQ_FILE_CHOOSER) return;
        ValueCallback<Uri[]> callback = fileCallback;
        fileCallback = null;
        if (callback == null) return;
        Uri[] result = null;
        if (resultCode == RESULT_OK && data != null && data.getData() != null) {
            result = new Uri[]{data.getData()};
        }
        callback.onReceiveValue(result);
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();
    }

    public class BioBridge {
        @JavascriptInterface
        public boolean available() {
            return BiometricManager.from(MainActivity.this)
                    .canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG)
                    == BiometricManager.BIOMETRIC_SUCCESS;
        }

        @JavascriptInterface
        public boolean hasKey() {
            String k = prefs.getString(KEY_DEVICE, "");
            return k != null && !k.isEmpty();
        }

        @JavascriptInterface
        public String getKey() {
            return prefs.getString(KEY_DEVICE, "");
        }

        @JavascriptInterface
        public void saveKey(String key) {
            prefs.edit().putString(KEY_DEVICE, key).commit();
        }

        @JavascriptInterface
        public void clearKey() {
            prefs.edit().remove(KEY_DEVICE).commit();
        }

        @JavascriptInterface
        public void authenticate(String title, String subtitle, String negative) {
            ui.post(() -> showBioPrompt(title, subtitle, negative));
        }
    }

    public class AppBridge {
        @JavascriptInterface
        public void setBackground(String color) {
            try {
                final int c = Color.parseColor(color.trim());
                ui.post(() -> {
                    web.setBackgroundColor(c);
                    getWindow().setBackgroundDrawable(new ColorDrawable(c));
                });
            } catch (IllegalArgumentException ignored) { }
        }

        @JavascriptInterface
        public void exitApp() {
            ui.post(() -> moveTaskToBack(true));
        }

        @JavascriptInterface
        public void installUpdate(String url, String fileName) {
            new Thread(() -> {
                File apk = null;
                try {
                    HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
                    conn.setInstanceFollowRedirects(true);
                    conn.setConnectTimeout(20000);
                    conn.setReadTimeout(60000);
                    String name = fileName == null || fileName.isEmpty() ? "Rento-update.apk" : fileName;
                    File dir = new File(getCacheDir(), "updates");
                    dir.mkdirs();
                    apk = new File(dir, name.replace('/', '-').replace('\\', '-'));
                    try (InputStream in = conn.getInputStream();
                         OutputStream os = new FileOutputStream(apk)) {
                        byte[] buf = new byte[65536];
                        int n;
                        while ((n = in.read(buf)) > 0) os.write(buf, 0, n);
                    }
                    final Uri uri = FileProvider.getUriForFile(MainActivity.this,
                            getPackageName() + ".fileprovider", apk);
                    final Intent it = new Intent(Intent.ACTION_VIEW)
                            .setDataAndType(uri, "application/vnd.android.package-archive")
                            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                                    | Intent.FLAG_ACTIVITY_NEW_TASK);
                    ui.post(() -> {
                        web.evaluateJavascript("window.__updateDone&&__updateDone()", null);
                        startActivity(it);
                    });
                } catch (Exception e) {
                    Log.e(TAG, "update failed", e);
                    final String msg = (e.getMessage() == null ? e.getClass().getSimpleName()
                            : e.getMessage()).replace("'", " ");
                    ui.post(() -> web.evaluateJavascript(
                            "window.__updateFail&&__updateFail('" + msg + "')", null));
                }
            }, "rento-update").start();
        }
    }

    private void showBioPrompt(String title, String subtitle, String negative) {
        if (prompt != null) return;
        Executor ex = ContextCompat.getMainExecutor(this);
        prompt = new BiometricPrompt(this, ex, new BiometricPrompt.AuthenticationCallback() {
            @Override
            public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult result) {
                prompt = null;
                web.post(() -> web.evaluateJavascript("window.__bioOk&&__bioOk()", null));
            }

            @Override
            public void onAuthenticationError(int errorCode, CharSequence errString) {
                prompt = null;
                boolean cancelled = errorCode == BiometricPrompt.ERROR_NEGATIVE_BUTTON
                        || errorCode == BiometricPrompt.ERROR_USER_CANCELED
                        || errorCode == BiometricPrompt.ERROR_CANCELED;
                final String js = "window.__bioFail&&__bioFail('" + (cancelled ? "cancel" : "error") + "')";
                web.post(() -> web.evaluateJavascript(js, null));
            }
        });
        BiometricPrompt.PromptInfo info = new BiometricPrompt.PromptInfo.Builder()
                .setTitle(title)
                .setSubtitle(subtitle)
                .setNegativeButtonText(negative)
                .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
                .setConfirmationRequired(false)
                .build();
        prompt.authenticate(info);
    }

    @Override
    public void onBackPressed() {
        if (web == null) {
            moveTaskToBack(true);
            return;
        }
        web.post(() -> web.evaluateJavascript(
                "(window.__onBack ? window.__onBack() : 'exit')", value -> {
                    if (value == null || value.contains("exit")) moveTaskToBack(true);
                }));
    }

    private void copyAssetDir(String assetPath, File dest) throws IOException {
        String[] names = getAssets().list(assetPath);
        if (names == null || names.length == 0) {
            File parent = dest.getParentFile();
            if (parent != null) parent.mkdirs();
            try (InputStream in = getAssets().open(assetPath);
                 OutputStream out = new FileOutputStream(dest)) {
                byte[] buf = new byte[65536];
                int n;
                while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            }
            return;
        }
        dest.mkdirs();
        for (String name : names) {
            copyAssetDir(assetPath + "/" + name, new File(dest, name));
        }
    }

    private void downloadAndShare(String url, String disposition, String mimeType) {
        new Thread(() -> {
            try {
                HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
                String cookie = CookieManager.getInstance().getCookie(url);
                if (cookie != null) conn.setRequestProperty("Cookie", cookie);
                String name = "rento-export";
                if (disposition != null) {
                    Matcher m = Pattern.compile("filename\\*=UTF-8''([^;]+)").matcher(disposition);
                    if (m.find()) {
                        name = URLDecoder.decode(m.group(1), "UTF-8");
                    } else {
                        m = Pattern.compile("filename=\"?([^\";]+)\"?").matcher(disposition);
                        if (m.find()) name = m.group(1);
                    }
                }
                File dir = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
                if (dir == null) dir = getFilesDir();
                dir.mkdirs();
                File out = new File(dir, name.replace('/', '-').replace('\\', '-'));
                final String fileName = out.getName();
                try (InputStream in = conn.getInputStream();
                     OutputStream os = new FileOutputStream(out)) {
                    byte[] buf = new byte[65536];
                    int n;
                    while ((n = in.read(buf)) > 0) os.write(buf, 0, n);
                }
                Uri uri = FileProvider.getUriForFile(this,
                        getPackageName() + ".fileprovider", out);
                final Intent send = new Intent(Intent.ACTION_SEND);
                send.setType(mimeType != null ? mimeType : "application/octet-stream");
                send.setClipData(ClipData.newRawUri(fileName, uri));
                send.putExtra(Intent.EXTRA_STREAM, uri);
                send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                final Intent chooser = Intent.createChooser(send, fileName);
                chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                ui.post(() -> startActivity(chooser));
            } catch (Exception e) {
                Log.e(TAG, "download failed", e);
                ui.post(() -> Toast.makeText(this, "Export failed: " + e.getMessage(),
                        Toast.LENGTH_LONG).show());
            }
        }).start();
    }
}
