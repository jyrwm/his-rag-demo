package his.rag.demo.controller;

import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import java.util.HashMap;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

@RestController
@RequestMapping("/api")
public class RagController {

    /** 上游检索引擎（本机 Python http_api.py） */
    private static final String UPSTREAM = "http://127.0.0.1:8102";

    @GetMapping(value = "/health")
    public HashMap<String, Object> health() {
        HashMap<String, Object> m = new HashMap<>();
        m.put("status", "ok");
        m.put("service", "his-rag-demo-backend");
        return m;
    }

    @GetMapping(value = "/search")
    public String search(@RequestParam(name = "q") String q,
                         @RequestParam(name = "topK") Integer topK) {
        Integer k = topK == null ? 3 : topK;
        try {
            String url = UPSTREAM + "/api/search?q=" + urlencode(q) + "&topK=" + k;
            return httpGet(url);
        } catch (Exception e) {
            return "{\"error\":\"upstream: " + e + "\"}";
        }
    }

    @PostMapping(value = "/ask")
    public String ask(@RequestParam(name = "query") String query,
                      @RequestParam(name = "topK") Integer topK) {
        Integer k = topK == null ? 3 : topK;
        try {
            String url = UPSTREAM + "/api/ask?q=" + urlencode(query) + "&topK=" + k;
            return httpGet(url);
        } catch (Exception e) {
            return "{\"error\":\"upstream: " + e + "\"}";
        }
    }

    private static String urlencode(String s) {
        if (s == null) return "";
        StringBuilder b = new StringBuilder();
        try {
            byte[] bytes = s.getBytes("utf-8");
            for (byte c : bytes) {
                int v = c & 0xff;
                if (v > 127 || v == 32 || v == 38 || v == 61 || v == 35) {
                    b.append("%").append(HEX.charAt(v >> 4)).append(HEX.charAt(v & 0xf));
                } else {
                    b.append((char) v);
                }
            }
        } catch (Exception e) {
            return "";
        }
        return b.toString();
    }

    private static final String HEX = "0123456789ABCDEF"; // 01234 56789ABCDEF

    private static String httpGet(String url) throws java.io.IOException, java.lang.InterruptedException {
        HttpRequest req = HttpRequest.newBuilder(URI.create(url)).GET().build();
        HttpResponse<String> resp = HttpClient.newBuilder().build().send(req,
                HttpResponse.BodyHandlers.ofString());
        return resp.body();
    }
}
