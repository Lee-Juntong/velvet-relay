package dev.velvet.relay;

import android.app.Activity;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.View;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.*;

public final class RelayActivity extends Activity {
    private SharedPreferences nodes;
    private WebView page;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE);
        nodes = getSharedPreferences("nodes", MODE_PRIVATE);
        home();
    }

    private Button button(String label) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextColor(0xff63204a);
        return b;
    }

    private void home() {
        if (page != null) {
            page.destroy();
            page = null;
        }
        ScrollView scroll = new ScrollView(this);
        LinearLayout stack = new LinearLayout(this);
        stack.setOrientation(LinearLayout.VERTICAL);
        stack.setPadding(48,96,48,64);
        scroll.addView(stack);
        TextView title = new TextView(this);
        title.setText("Velvet Relay");
        title.setTextSize(32);
        title.setTextColor(0xff63204a);
        stack.addView(title);
        TextView help = new TextView(this);
        help.setText("Paste a private link from a trusted computer. Scan its QR with your camera to copy the link.");
        help.setPadding(0,32,0,32);
        stack.addView(help);
        final EditText entry = new EditText(this);
        entry.setHint("Private pairing link");
        entry.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        stack.addView(entry);
        Button pair = button("Pair node");
        stack.addView(pair);
        pair.setOnClickListener(new View.OnClickListener() {
            public void onClick(View view) {
                Uri u = Uri.parse(entry.getText().toString().trim());
                if (valid(u) && u.getFragment()!=null && u.getFragment().matches("[a-zA-Z0-9_-]{24,}")) {
                    String origin = u.getScheme()+"://"+u.getAuthority();
                    nodes.edit().putBoolean(origin,true).apply();
                    open(origin+"/#"+u.getFragment());
                } else entry.setError("Use HTTPS or local loopback and a complete private key");
            }
        });
        for (final String origin : nodes.getAll().keySet()) {
            Button b = button(origin);
            b.setOnClickListener(new View.OnClickListener() {
                public void onClick(View v) { open(origin+"/"); }
            });
            b.setOnLongClickListener(new View.OnLongClickListener() {
                public boolean onLongClick(View v) {
                    nodes.edit().remove(origin).apply();
                    WebStorage.getInstance().deleteOrigin(origin);
                    home();
                    return true;
                }
            });
            stack.addView(b);
        }
        Button demo = button("Try demo");
        demo.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { open(null); }
        });
        stack.addView(demo);
        setContentView(scroll);
    }

    private boolean valid(Uri u) {
        return u.getHost()!=null && u.getUserInfo()==null && ("https".equals(u.getScheme()) ||
            ("http".equals(u.getScheme()) && "127.0.0.1".equals(u.getHost())));
    }

    private void open(String url) {
        page = new WebView(this);
        page.getSettings().setJavaScriptEnabled(true);
        page.getSettings().setDomStorageEnabled(true);
        page.getSettings().setAllowFileAccess(false);
        page.getSettings().setAllowContentAccess(false);
        page.setWebChromeClient(new WebChromeClient());
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest req) {
                return !valid(req.getUrl());
            }
        });
        setContentView(page);
        if (url!=null) page.loadUrl(url);
        else try {
            java.io.BufferedReader in = new java.io.BufferedReader(new java.io.InputStreamReader(getAssets().open("phone.html"), "UTF-8"));
            StringBuilder html = new StringBuilder();
            String line;
            while ((line=in.readLine())!=null) html.append(line).append('\n');
            in.close();
            page.loadDataWithBaseURL("https://demo.invalid/",html.toString(),"text/html","UTF-8",null);
        } catch (java.io.IOException e) { home(); }
    }

    @Override public void onBackPressed() {
        if (page!=null) home(); else super.onBackPressed();
    }
}
