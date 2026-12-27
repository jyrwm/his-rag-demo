package his.rag.demo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication(scanBasePackages = { "his.rag.demo" })
public class HisRagApplication {

    public static void main(String[] args) {
        SpringApplication.run(HisRagApplication.class, args);
    }
}
