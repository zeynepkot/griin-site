# Griin web sitesi: kurulum rehberi

Bu klasör griin.com.tr sitesinin tamamıdır. Kurulumdan sonra metinleri, fotoğrafları, ürünleri ve tarifleri `griin.com.tr/admin` adresindeki panelden kod yazmadan değiştirebilirsin.

## Klasörde neler var?

| Klasör / dosya | Ne işe yarar |
|---|---|
| `content/` | Sitenin tüm metinleri (TR + EN). Panel bu dosyaları düzenler. |
| `static/` | Tasarım (css), fotoğraflar, logo ve yönetim paneli (`admin/`). |
| `build.py` | İçerikten siteyi üretir. Netlify bunu her değişiklikte otomatik çalıştırır. |
| `netlify.toml` | Netlify ayarları. Dokunmana gerek yok. |

## Bir kerelik kurulum (yaklaşık 30–45 dakika)

### 1. GitHub hesabı ve depo
1. github.com'da ücretsiz hesap aç.
2. Sağ üstten **New repository** seç. Adı `griin-site` olsun ve **Private** işaretle.
3. Açılan sayfada **uploading an existing file** linkine tıkla ve bu klasörün **içindeki** tüm dosya ve klasörleri sürükle. `dist` ve `dist_preview` klasörlerini yükleme (zaten gönderdiğim zip'te bunlar yok).
4. **Commit changes** ile kaydet.

### 2. Panel ayarı
GitHub'da `static/admin/config.yml` dosyasını aç, kalem simgesine tıkla ve şu satırdaki `GITHUB-KULLANICI-ADIN` kısmını kendi kullanıcı adınla değiştir:
```
repo: GITHUB-KULLANICI-ADIN/griin-site
```

### 3. Netlify'a bağlama
1. netlify.com'a GitHub hesabınla giriş yap.
2. **Add new project → Import an existing project → GitHub** yolunu izle ve `griin-site` deposunu seç.
3. Ayarlar `netlify.toml` dosyasından otomatik gelir. **Deploy** de.
4. Birkaç dakika sonra site `xxx.netlify.app` gibi geçici bir adreste açılır. Önce orada kontrol et.

### 4. Panele giriş izni (GitHub ile giriş)
1. GitHub'da **Settings → Developer settings → OAuth Apps → New OAuth App** yolunu izle.
   - Homepage URL: `https://griin.com.tr`
   - Authorization callback URL: `https://api.netlify.com/auth/done`
2. Oluşan **Client ID** ve **Client Secret** bilgilerini kopyala.
3. Netlify'da sitenin **Project configuration → Access & security → OAuth → Install provider** bölümüne gir, GitHub'ı seç ve bu iki bilgiyi yapıştır.
4. Artık `siteadresi/admin` adresine gidip **Login with GitHub** ile panele girebilirsin.

### 5. Alan adını bağlama
1. Netlify'da **Domain management → Add a domain** seç ve `griin.com.tr` yaz.
2. Netlify sana DNS kayıtlarını gösterir. Bunları alan adını aldığın firmanın (Natro, İsimtescil vb.) panelinde güncelle. Hangi kaydın nereye girileceğini firmanın adıyla bana sorabilirsin.
3. HTTPS (kilit simgesi) Netlify tarafından otomatik ve ücretsiz kurulur.

### 6. Google'a bildirme
1. search.google.com/search-console adresine git, `griin.com.tr` alan adını ekle ve doğrula.
2. **Sitemaps** bölümüne `sitemap.xml` yaz ve gönder.

## Form mesajları nereye gelir?
B2B teklif ve iletişim formları Netlify'ın **Forms** bölümüne düşer. Netlify'da **Forms → Form notifications** altından her yeni mesajın e-postana gelmesini ayarla.

## Yayına almadan önce yapılacaklar
- [ ] Logo dosyasını yükle (Panel → Genel ayarlar → Logo)
- [ ] Gerçek ürün fotoğraflarını yükle. Şu an yer tutucu görseller var.
- [ ] WhatsApp numarası, telefon ve CHIBI linkini gir (Genel ayarlar)
- [ ] KVKK metnindeki köşeli parantezleri doldur ve bir hukukçuya kontrol ettir
- [ ] Ürün bilgilerini (gramaj, raf ömrü, saklama) doğrula
- [ ] "Soğuk zincir" ve "elden ele dolaşmadan paketlenir" ifadelerinin doğru olduğunu teyit et
- [ ] Besin değerlerini yalnızca laboratuvar sonucu gelince aç (her ürünün ayarında "Besin değerleri tablosunu göster")

## İleride online mağaza (Shopify / Ikas)
Mağaza açıldığında linkini **Genel ayarlar → Online mağaza linki** alanına yapıştırman yeterli. "Nereden alınır" sayfasındaki "Yakında" etiketi o zaman "Mağazaya git" butonuna dönüşür. 
