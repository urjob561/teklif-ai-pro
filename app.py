import os, requests
import gradio as gr
from google import genai
from fpdf import FPDF

GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "").strip()
client = genai.Client(api_key=GEMINI_KEY)
MODEL = "gemini-3.1-flash-lite"
SAYAC = {}

def hdr(tok=None):
    h = {"apikey": SUPABASE_KEY, "Content-Type": "application/json", "Prefer": "resolution=merge-duplicates,return=representation"}
    if tok: h["Authorization"] = f"Bearer {tok}"
    return h

def tr_temizle(metin):
    t = str(metin).translate(str.maketrans("çğıöşüÇĞİÖŞÜ—–•‘’“”₺", "cgiosuCGIOSU--*''\"\"T"))
    return t.encode("latin-1", "ignore").decode("latin-1")

def kayit(e, s):
    if not e or not s or len(s.strip()) < 6: return "⚠️ Geçerli bir e-posta ve en az 6 haneli şifre girin."
    try:
        r = requests.post(f"{SUPABASE_URL}/auth/v1/signup", headers=hdr(), json={"email": e.strip(), "password": s.strip()}, timeout=10)
        if r.status_code in (200, 201): return "✅ Üyelik oluşturuldu! Şimdi Giriş Yap sekmesinden oturum açabilirsiniz."
        return f"ℹ️ {r.json().get('msg') or 'Bu e-posta zaten kayıtlı, giriş yapabilirsiniz.'}"
    except Exception as ex: return f"❌ Bağlantı Hatası: {ex}"

def giris(e, s):
    if not e or not s: return "⚠️ E-posta ve şifre girin.", None
    mail = e.strip().lower()
    try:
        r = requests.post(f"{SUPABASE_URL}/auth/v1/token?grant_type=password", headers=hdr(), json={"email": mail, "password": s.strip()}, timeout=10)
        d = r.json()
        u = d.get("user") or (d if d.get("id") else None)
        if r.status_code == 200 and u and d.get("access_token"):
            uid, tok = u["id"], d["access_token"]
            if mail == "tubax078@gmail.com": return f"✅ Yönetici PRO Oturumu Açıldı ({mail})", {"id": uid, "email": mail, "token": tok, "plan": "pro", "kalan": 999}
            kalan = SAYAC.get(mail, 3)
            if kalan <= 0: return "🚫 **Ücretsiz 3 deneme hakkınız dolmuştur.** Sınırsız erişim (299 TL / Ay) için **tubax078@gmail.com** ile iletişime geçin.", None
            return f"✅ Oturum Açıldı ({mail}) | Kalan Ücretsiz Teklif Hakkı: **{kalan}**", {"id": uid, "email": mail, "token": tok, "plan": "ucretsiz", "kalan": kalan}
        return "❌ Giriş Hatası: Bilgileri kontrol edin.", None
    except Exception as ex: return f"❌ Bağlantı Hatası: {ex}", None

def hak_kontrol(o):
    if not o or not isinstance(o, dict): return False, "🔒 **Lütfen önce üst bölümden giriş yapın.**", o
    if o.get("plan") == "pro" or o.get("email") == "tubax078@gmail.com": return True, "✅ Sınırsız PRO Kullanım", o
    k = SAYAC.get(o["email"], o.get("kalan", 3))
    if k <= 0: return False, "🚫 **Ücretsiz 3 deneme hakkınız dolmuştur.** Sınırsız paket (299 TL / Ay) için **tubax078@gmail.com** ile iletişime geçin.", o
    SAYAC[o["email"]] = k - 1
    o["kalan"] = k - 1
    return True, f"ℹ️ Kalan Ücretsiz Teklif Hakkınız: **{k - 1}**", o

def pdf_uret(firma, musteri, baslik, metin):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 210, 35, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_xy(12, 10)
    pdf.cell(0, 8, tr_temizle(firma.upper()), ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(12)
    pdf.cell(0, 6, f"KURUMSAL FIYAT TEKLIFI & IS PLANI  |  Sayin: {tr_temizle(musteri)}", ln=True)
    pdf.set_text_color(30, 41, 59)
    pdf.set_xy(12, 44)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, tr_temizle(baslik), ln=True)
    pdf.ln(3)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(186, 6, tr_temizle(metin).replace("**", "").replace("###", "").replace("##", ""))
    yol = "/tmp/kurumsal_teklif.pdf"
    pdf.output(yol)
    return yol

def teklif_hazirla(firma, musteri, baslik, kapsam, fiyatlar, sure, o):
    ok, msj, o = hak_kontrol(o)
    if not ok: return msj, None, o
    if not firma or not musteri or not kapsam: return "⚠️ Lütfen Firma Adı, Müşteri Adı ve İş Kapsamı alanlarını doldurun.", None, o
    prompt = f"Sen kıdemli bir Kurumsal Satış Direktörüsün. Resmi ve ikna edici Kurumsal Fiyat Teklifi hazırla. ASLA [İlgili Kişi] veya [Tutar] gibi köşeli parantezli boşluk bırakma; verilen bilgilerle doğrudan müşteriye gönderilmeye hazır eksiksiz metin yaz:\nFirma: {firma}\nMüşteri: {musteri}\nBaşlık: {baslik}\nKapsam: {kapsam}\nFiyatlar: {fiyatlar}\nSüre/Ödeme: {sure}"
    try:
        yanit = client.models.generate_content(model=MODEL, contents=prompt).text
        return f"{msj}\n\n---\n\n{yanit}", pdf_uret(firma, musteri, baslik or "Hizmet Teklifi", yanit), o
    except Exception as ex: return f"❌ Hata: {ex}", None, o

def itiraz_yanitla(itiraz, tutar, avantaj, o):
    ok, msj, o = hak_kontrol(o)
    if not ok: return msj, o
    prompt = f"Müşteri itirazı: '{itiraz}'. Tutar: {tutar}. Avantajlarımız: {avantaj}. Fiyattan taviz vermeden ikna edici yanıt ve ödeme planı önerisi yaz."
    try: return f"{msj}\n\n---\n\n{client.models.generate_content(model=MODEL, contents=prompt).text}", o
    except Exception as ex: return f"❌ Hata: {ex}", o

def sozlesme_ozeti(firma, musteri, kapsam, tutar, o):
    ok, msj, o = hak_kontrol(o)
    if not ok: return msj, o
    prompt = f"{firma} ile {musteri} arasındaki '{kapsam}' işi ({tutar}) için teslimat, revize ve ödeme şartlarını içeren İş Kabul Protokolü taslağı yaz."
    try: return f"{msj}\n\n---\n\n{client.models.generate_content(model=MODEL, contents=prompt).text}", o
    except Exception as ex: return f"❌ Hata: {ex}", o
css = ".file-preview-holder, .label-wrap, [data-testid=file] div, [data-testid=file] span, .svelte-1ipelgc { background: #09090b !important; color: #f8fafc !important; border-color: #27272a !important; } #mini-dil .token, #mini-dil .token-remove, #mini-dil button, #mini-dil span, #mini-dil svg { background: #09090b !important; color: #f8fafc !important; border: none !important; box-shadow: none !important; } [data-testid=file], .file-preview, .file-preview-holder, .empty, .unpadded_box, .block.padded { background: #09090b !important; color: #f8fafc !important; border-color: #27272a !important; } #mini-dil, #mini-dil .wrap, #mini-dil .wrap-inner, #mini-dil input, #mini-dil ul, #mini-dil li { background: #09090b !important; color: #f8fafc !important; border-color: #27272a !important; } #mini-dil { max-width: 145px !important; } body,.gradio-container{background:#000000!important;color:#f8fafc!important}.block,.form,.tabs{background:#09090b!important;border:1px solid #1f2937!important;box-shadow:none!important}input,textarea,select{background:#09090b!important;color:#f8fafc!important;border:1px solid #334155!important}button.primary{background:#1d4ed8!important;color:#fff!important;border:none!important}.tab-nav button{background:#1e293b!important;color:#94a3b8!important;border:1px solid #334155!important;margin-right:6px!important}.tab-nav button.selected{background:#1d4ed8!important;color:#fff!important}.prose *,.markdown *,li,p,span,label,strong{color:#f8fafc!important}"

with gr.Blocks(title="TeklifAI Pro | Kurumsal Teklif & İhale Motoru") as app:
    
    DIL_JS = "(raw)=>{const d=Array.isArray(raw)?raw[0]:raw;const m={English:{'Motoru':'Enterprise Proposal & Tender Engine','Ajanslar':'Multilingual PDF quotes in 15s.','Başlamak için':'🔒 Please sign in to start.','Yönetici PRO':'👑 Admin PRO Session Active (tubax078@gmail.com)','Giriş Yap':'Sign In','Yeni Üyelik':'Create Free Account','Kurumsal E-posta':'Business Email','Şifre':'Password','Oturum Aç':'Sign In','1. Kurumsal':'1. Corporate Proposal & PDF','2. Fiyat':'2. Price Objection Engine','3. İş Kabul':'3. Delivery Protocol','Teklif Veren':'Your Company','Müşteri / Kurum':'Client Name','Teklif Başlığı':'Proposal Title','Teslim Süresi':'Delivery & Payment','Yapılacak İşin':'Scope of Work','Fiyat Kalemleri':'Pricing & Total','Kurumsal Teklifi':'Generate Proposal & PDF','Atlas':'e.g. Apex Construction','Yılmaz':'e.g. Global Tech Corp','Anahtar Teslim':'e.g. Office Renovation','15 İş Günü':'e.g. 15 Business Days','120 m':'e.g. 120 sqm painting','Malzeme:':'e.g. $13,000 Total'},Deutsch:{"Başlamak için giriş yapın":"🔒 Bitte melden Sie sich an.","15 İş Günü":"z.B. 15 Werktage | 50% Anzahlung",'Motoru':'Angebotsmotor','Ajanslar':'PDF-Angebote in 15 Sek.','Yönetici PRO':'👑 Admin PRO aktiv (tubax078@gmail.com)','Giriş Yap':'Anmelden','Yeni Üyelik':'Konto erstellen','Kurumsal E-posta':'E-Mail','Şifre':'Passwort','Oturum Aç':'Anmelden','1. Kurumsal':'1. Angebot & PDF','2. Fiyat':'2. Preiseinwand','3. İş Kabul':'3. Protokoll','Teklif Veren':'Firmenname','Müşteri / Kurum':'Kundenname','Teklif Başlığı':'Angebotstitel','Teslim Süresi':'Lieferzeit','Yapılacak İşin':'Leistungsumfang','Fiyat Kalemleri':'Preispositionen','Kurumsal Teklifi':'Angebot erstellen','Atlas':'z.B. Müller Bau','Yılmaz':'z.B. Weber AG'},Français:{"Başlamak için giriş yapın":"🔒 Veuillez vous connecter.","15 İş Günü":"ex. 15 Jours Ouvrés | 50% Acompte",'Motoru':'Moteur de Devis','Ajanslar':'Devis PDF en 15s.','Yönetici PRO':'👑 Session PRO active (tubax078@gmail.com)','Giriş Yap':'Connexion','Yeni Üyelik':'Créer un compte','Kurumsal E-posta':'E-mail','Şifre':'Mot de passe','Oturum Aç':'Se connecter','1. Kurumsal':'1. Devis & PDF','2. Fiyat':'2. Objections','3. İş Kabul':'3. Protocole','Teklif Veren':'Entreprise','Müşteri / Kurum':'Client','Teklif Başlığı':'Titre','Teslim Süresi':'Délai','Yapılacak İşin':'Travaux','Fiyat Kalemleri':'Prix','Kurumsal Teklifi':'Générer PDF','Atlas':'ex. Dupont SAS','Yılmaz':'ex. Groupe Martin'},Italiano:{"Başlamak için giriş yapın":"🔒 Accedi o registrati per iniziare.","15 İş Günü":"es. 15 Giorni Lavorativi | 50% Acconto","Anahtar Teslim":"es. Ristrutturazione ufficio","120 m":"es. 120 mq tinteggiatura","Malzeme:":"es. Materiali: 8.500 €",'Motoru':'Motore Preventivi','Ajanslar':'Preventivi PDF in 15s.','Yönetici PRO':'👑 Sessione PRO attiva (tubax078@gmail.com)','Giriş Yap':'Accedi','Yeni Üyelik':'Crea account','Kurumsal E-posta':'Email','Şifre':'Password','Oturum Aç':'Accedi','1. Kurumsal':'1. Preventivo & PDF','2. Fiyat':'2. Obiezioni','3. İş Kabul':'3. Protocollo','Teklif Veren':'Azienda','Müşteri / Kurum':'Cliente','Teklif Başlığı':'Titolo','Teslim Süresi':'Tempi','Yapılacak İşin':'Lavori','Fiyat Kalemleri':'Prezzi','Kurumsal Teklifi':'Genera PDF','Atlas':'es. Rossi Srl','Yılmaz':'es. Bianchi SpA'},Русский:{"Başlamak için giriş yapın":"🔒 Войдите, чтобы начать.","15 İş Günü":"Напр: 15 рабочих дней",'Motoru':'Генератор КП','Ajanslar':'PDF-сметы за 15 сек.','Yönetici PRO':'👑 Активна PRO-сессия (tubax078@gmail.com)','Giriş Yap':'Вход','Yeni Üyelik':'Создать аккаунт','Kurumsal E-posta':'Email','Şifre':'Пароль','Oturum Aç':'Войти','1. Kurumsal':'1. КП и PDF','2. Fiyat':'2. Возражения','3. İş Kabul':'3. Протокол','Teklif Veren':'Компания','Müşteri / Kurum':'Клиент','Teklif Başlığı':'Заголовок','Teslim Süresi':'Сроки','Yapılacak İşin':'Объем работ','Fiyat Kalemleri':'Смета','Kurumsal Teklifi':'Создать PDF','Atlas':'Напр: СтройКом','Yılmaz':'Напр: Вектор'},العربية:{"Başlamak için giriş yapın":"🔒 يرجى تسجيل الدخول للبدء.","15 İş Günü":"مثال: 15 يوم عمل",'Motoru':'محرك عروض الأسعار','Ajanslar':'عروض PDF في 15 ثانية.','Yönetici PRO':'👑 جلسة المدير نشطة (tubax078@gmail.com)','Giriş Yap':'دخول','Yeni Üyelik':'إنشاء حساب','Kurumsal E-posta':'البريد','Şifre':'كلمة المرور','Oturum Aç':'دخول','1. Kurumsal':'1. العرض وPDF','2. Fiyat':'2. الاعتراضات','3. İş Kabul':'3. البروتوكول','Teklif Veren':'اسم شركتك','Müşteri / Kurum':'العميل','Teklif Başlığı':'العنوان','Teslim Süresi':'المدة','Yapılacak İşin':'نطاق العمل','Fiyat Kalemleri':'الأسعار','Kurumsal Teklifi':'إنشاء PDF','Atlas':'مثال: شركة البناء','Yılmaz':'مثال: مجموعة الأفق'}}[d]||{};document.querySelectorAll('h1,p,span,button,label,strong').forEach(e=>{if(e.children.length>0&&e.tagName!=='H1')return;if(!e.dataset.trO)e.dataset.trO=e.textContent.trim();const o=e.dataset.trO;if(d==='Türkçe'){e.textContent=o;return;}let ok=false;for(const k in m)if(o.includes(k)){e.textContent=(o.startsWith('🏛️')?'🏛️ TeklifAI Pro — ':'')+m[k];ok=true;break;}if(!ok)e.textContent=o;});document.querySelectorAll('input,textarea').forEach(e=>{if(!e.dataset.trP&&e.placeholder)e.dataset.trP=e.placeholder;const o=e.dataset.trP;if(!o)return;if(d==='Türkçe'){e.placeholder=o;return;}let ok=false;for(const k in m)if(o.includes(k)){e.placeholder=m[k];ok=true;break;}if(!ok)e.placeholder=o;});return [d];}"

    st = gr.State(None)
    gr.Markdown("# 🏛️ TeklifAI Pro — Kurumsal Teklif & İhale Dosyası Motoru\n*Ajanslar, inşaat/tadilat firmaları, emlak ofisleri ve KOBİ'ler için 15 saniyede PDF fiyat teklifi.*")
    with gr.Row():
        with gr.Column(scale=2):
            with gr.Tab("Giriş Yap"):
                em = gr.Textbox(label="Kurumsal E-posta", placeholder="ornek@firma.com")
                pw = gr.Textbox(label="Şifre", type="password", placeholder="••••••••")
                gb = gr.Button("Oturum Aç", variant="primary")
            with gr.Tab("Yeni Üyelik Oluştur (İlk 3 Teklif Ücretsiz)"):
                nem = gr.Textbox(label="E-posta Adresiniz", placeholder="ornek@firma.com")
                npw = gr.Textbox(label="Şifre Belirleyin (En az 6 karakter)", type="password")
                kb = gr.Button("Ücretsiz Hesap Oluştur", variant="primary")
        with gr.Column(scale=3):
            with gr.Row():
                with gr.Column(scale=3):
                    dm = gr.Markdown("🔒 **Başlamak için giriş yapın veya ücretsiz üyelik oluşturun.**")
                with gr.Column(scale=1, min_width=130):
                    dil_sec = gr.Dropdown(["Türkçe","English","Deutsch","Français","Italiano","Русский","العربية"], value="Türkçe", show_label=False, elem_id="mini-dil")

    with gr.Tab("1. Kurumsal Teklif & PDF Oluşturucu"):
        with gr.Row():
            f_ad = gr.Textbox(label="Teklif Veren Firma Adı", placeholder="Örn: Atlas Mimarlık & Tadilat")
            m_ad = gr.Textbox(label="Müşteri / Kurum Adı", placeholder="Örn: Yılmaz İnşaat A.Ş.")
        with gr.Row():
            is_baslik = gr.Textbox(label="Teklif Başlığı", placeholder="Örn: Anahtar Teslim Ofis Yenileme Teklifi")
            sure_txt = gr.Textbox(label="Teslim Süresi & Ödeme Şartı", placeholder="Örn: 15 İş Günü | %50 Peşin, %50 Teslimde")
        kapsam_txt = gr.Textbox(lines=3, label="Yapılacak İşin Kapsamı", placeholder="Örn: 120 m² ofis boya, asma tavan, elektrik tesisatı...")
        fiyat_txt = gr.Textbox(lines=2, label="Fiyat Kalemleri ve Toplam Tutar", placeholder="Örn: Malzeme: 85.000 TL + İşçilik: 45.000 TL | Toplam: 130.000 TL + KDV")
        b_teklif = gr.Button("Kurumsal Teklifi ve PDF Dosyasını Oluştur", variant="primary")
        with gr.Row():
            out_teklif = gr.Markdown()
            out_pdf = gr.File(label="📄 İndirilebilir Resmi PDF Teklif Dosyası")

    with gr.Tab("2. Fiyat İtirazı & İndirim İkna Motoru"):
        it_txt = gr.Textbox(lines=2, label="Müşterinin İtirazı / Mesajı", placeholder="Örn: Başka bir yer 20.000 TL daha düşük fiyat verdi.")
        with gr.Row():
            tut_txt = gr.Textbox(label="Teklif Ettiğiniz Tutar", placeholder="Örn: 130.000 TL")
            av_txt = gr.Textbox(label="Güçlü Yönleriniz / Farkınız", placeholder="Örn: 1. sınıf malzeme, 2 yıl yazılı garanti")
        b_itiraz = gr.Button("İkna Edici Yanıt Oluştur", variant="primary")
        out_itiraz = gr.Markdown()

    with gr.Tab("3. İş Kabul & Teslim Şartları Özeti"):
        with gr.Row():
            s_firma = gr.Textbox(label="Hizmet Veren Firma", placeholder="Firma Adınız")
            s_must = gr.Textbox(label="Müşteri Adı", placeholder="Müşteri Adı")
        s_kapsam = gr.Textbox(lines=2, label="Anlaşılan İş ve Tutar", placeholder="İşin özeti ve toplam bedel...")
        b_soz = gr.Button("Teslim & Ödeme Protokolü Hazırla", variant="primary")
        out_soz = gr.Markdown()

    kb.click(kayit, [nem, npw], [dm])
    gb.click(giris, [em, pw], [dm, st]).then(None, [dil_sec], [dil_sec], js=DIL_JS)
    b_teklif.click(teklif_hazirla, [f_ad, m_ad, is_baslik, kapsam_txt, fiyat_txt, sure_txt, st], [out_teklif, out_pdf, st])
    b_itiraz.click(itiraz_yanitla, [it_txt, tut_txt, av_txt, st], [out_itiraz, st])
    b_soz.click(sozlesme_ozeti, [s_firma, s_must, s_kapsam, tut_txt, st], [out_soz, st])

    dil_sec.change(None, [dil_sec], [dil_sec], js=DIL_JS)
if __name__ == "__main__":
    app.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)), theme=gr.themes.Base(neutral_hue="zinc", primary_hue="blue"), css=css)
