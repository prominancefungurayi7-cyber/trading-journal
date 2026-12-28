package local.trade.journal;
import android.app.Activity;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;
public class Journal extends Activity {
    WebView view;
    String home = "http://127.0.0.1:5786/";
    public void onCreate(Bundle saved) {
        super.onCreate(saved);
        view = new WebView(this);
        view.getSettings().setJavaScriptEnabled(true);
        view.getSettings().setDomStorageEnabled(true);
        view.getSettings().setAllowFileAccess(false);
        view.setWebChromeClient(new WebChromeClient());
        view.setWebViewClient(new WebViewClient(){
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r){
                return !r.getUrl().toString().startsWith(home);
            }
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e){
                if(r.isForMainFrame()) prompt();
            }
        });
        String token = getIntent().getStringExtra("pair");
        if(token != null && token.matches("[a-f0-9]{64}"))
            getSharedPreferences("journal",0).edit().putString("key",token).apply();
        connect();
    }
    void connect(){
        String key = getSharedPreferences("journal",0).getString("key","");
        if(key.isEmpty()){prompt();return;}
        setContentView(view);
        view.loadUrl(home+"?pair="+key);
    }
    void prompt(){
        Button button = new Button(this);
        button.setText("On your trusted PC open Manage > Android connection. Connect by Wi-Fi using Wireless debugging or USB. Tap to retry.");
        button.setOnClickListener(v -> connect());
        setContentView(button);
    }
}
