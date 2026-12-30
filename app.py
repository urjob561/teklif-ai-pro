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
    
    DIL_JS = "(raw)=>{const d=Array.isArray(raw)?raw[0]:raw;const m={English:{'Giriş Yap':'Sign In','Oturum Aç':'Sign In','Kurumsal E-posta':'Business Email','Şifre':'Password','1. Kurumsal Teklif & PDF Oluşturucu':'1. Corporate Proposal & PDF','Teklif Veren Firma Adı':'Your Company Name','Müşteri / Kurum Adı':'Client / Organization Name','Teklif Başlığı':'Proposal Title','Teslim Süresi & Ödeme Şartı':'Delivery & Payment Terms','Yapılacak İşin Kapsamı':'Scope of Work','Fiyat Kalemleri ve Toplam Tutar':'Pricing & Total Amount','Kurumsal Teklifi ve PDF Dosyasını Oluştur':'Generate Proposal & PDF'},Deutsch:{'Giriş Yap':'Anmelden','Oturum Aç':'Anmelden','Kurumsal E-posta':'Geschäftliche E-Mail','Şifre':'Passwort','Teklif Veren Firma Adı':'Ihr Firmenname','Müşteri / Kurum Adı':'Kundenname','Kurumsal Teklifi ve PDF Dosyasını Oluştur':'Angebot & PDF erstellen'},Français:{'Giriş Yap':'Connexion','Oturum Aç':'Se connecter','Teklif Veren Firma Adı':'Votre Entreprise','Müşteri / Kurum Adı':'Nom du Client','Kurumsal Teklifi ve PDF Dosyasını Oluştur':'Générer Devis & PDF'},Italiano:{'Giriş Yap':'Accedi','Oturum Aç':'Accedi','Teklif Veren Firma Adı':'La Tua Azienda','Müşteri / Kurum Adı':'Nome Cliente','Kurumsal Teklifi ve PDF Dosyasını Oluştur':'Genera Preventivo & PDF'},Русский:{'Giriş Yap':'Вход','Oturum Aç':'Войти','Teklif Veren Firma Adı':'Ваша компания','Müşteri / Kurum Adı':'Имя клиента','Kurumsal Teklifi ve PDF Dosyasını Oluştur':'Создать КП и PDF'},العربية:{'Giriş Yap':'دخول','Oturum Aç':'دخول','Teklif Veren Firma Adı':'اسم شركتك','Müşteri / Kurum Adı':'اسم العميل','Kurumsal Teklifi ve PDF Dosyasını Oluştur':'إنشاء العرض وملف PDF'}}[d]||{};document.querySelectorAll('label span,button').forEach(e=>{if(!e.dataset.trT)e.dataset.trT=e.textContent.trim();e.textContent=m[e.dataset.trT]||e.dataset.trT;});const phMap={English:{'Yılmaz':'e.g. Global Tech Corp.','Atlas':'e.g. Apex Construction Ltd.','Anahtar Teslim':'e.g. Turnkey Office Renovation','15 İş Günü':'e.g. 15 Business Days | 50% Upfront','250 m2':'e.g. 250 sqm office painting & electrical...','85.000':'e.g. Materials: $8,500 + Labor: $4,500 | Total: $13,000','firma.com':'name@company.com'},Deutsch:{'Yılmaz':'z.B. Weber Holding AG','Atlas':'z.B. Müller Bau GmbH','15 İş Günü':'z.B. 15 Werktage | 50% Anzahlung'},Français:{'Yılmaz':'ex. Groupe Martin','Atlas':'ex. Bâtiment Dupont','15 İş Günü':'ex. 15 Jours Ouvrés | 50% Acompte'},Italiano:{'Yılmaz':'es. Gruppo Bianchi','Atlas':'es. Edilizia Rossi','15 İş Günü':'es. 15 Giorni Lavorativi'},Русский:{'Yılmaz':'Напр: Вектор Холдинг','Atlas':'Напр: СтройКом ООО','15 İş Günü':'Напр: 15 рабочих дней'},العربية:{'Yılmaz':'مثال: مجموعة الأفق','Atlas':'مثال: شركة البناء الحديثة','15 İş Günü':'مثال: 15 يوم عمل'}}[d]||{};document.querySelectorAll('input,textarea').forEach(el=>{if(!el.dataset.trP&&el.placeholder)el.dataset.trP=el.placeholder;if(el.dataset.trP){let yeni=el.dataset.trP;for(const k in phMap){if(el.dataset.trP.includes(k))yeni=phMap[k];}el.placeholder=yeni;}});const hMap={English:['🏛️ TeklifAI Pro — Enterprise Proposal & Tender Engine','Multilingual PDF price quotes in 15 seconds for construction, real estate & SMEs.','🔒 Please sign in or register for free to get started.'],Deutsch:['🏛️ TeklifAI Pro — Angebots- & Ausschreibungsmotor','Mehrsprachige PDF-Preisangebote in 15 Sekunden für Bau, Immobilien & KMU.','🔒 Bitte melden Sie sich an, um zu starten.'],Français:['🏛️ TeklifAI Pro — Moteur de Devis & Appels d’Offres','Devis PDF multilingues en 15 secondes pour BTP, immobilier et PME.','🔒 Veuillez vous connecter pour commencer.'],Italiano:['🏛️ TeklifAI Pro — Motore di Preventivi & Gare','Preventivi PDF multilingue in 15 secondi per edilizia, immobiliare e PMI.','🔒 Accedi o registrati per iniziare.'],Русский:['🏛️ TeklifAI Pro — Генератор Коммерческих Предложений','Мультиязычные PDF-сметы за 15 секунд для бизнеса.','🔒 Войдите или зарегистрируйтесь, чтобы начать.'],العربية:['🏛️ TeklifAI Pro — محرك عروض الأسعار والمناقصات','عروض أسعار PDF متعددة اللغات في 15 ثانية.','🔒 يرجى تسجيل الدخول للبدء.'],Türkçe:['🏛️ TeklifAI Pro — Kurumsal Teklif & İhale Dosyası Motoru','Ajanslar, inşaat/tadilat firmaları, emlak ofisleri ve KOBİ’ler için 15 saniyede PDF fiyat teklifi.','🔒 Başlamak için giriş yapın veya ücretsiz üye olun.']}[d];if(hMap){const h1=document.querySelector('.markdown h1');if(h1)h1.textContent=hMap[0];const ps=document.querySelectorAll('.markdown p');if(ps[0])ps[0].textContent=hMap[1];if(ps[1]&&ps[1].textContent.includes('🔒'))ps[1].textContent=hMap[2];}const proMap={English:'👑 Admin PRO Session Active (tubax078@gmail.com)',Deutsch:'👑 Admin PRO-Sitzung aktiv (tubax078@gmail.com)',Français:'👑 Session PRO Administrateur active (tubax078@gmail.com)',Italiano:'👑 Sessione PRO Amministratore attiva (tubax078@gmail.com)',Русский:'👑 Активна PRO-сессия администратора (tubax078@gmail.com)',العربية:'👑 جلسة المدير الاحترافية نشطة (tubax078@gmail.com)',Türkçe:'👑 Yönetici PRO Oturumu Açıldı (tubax078@gmail.com)'};document.querySelectorAll('.markdown p, .markdown strong').forEach(el=>{if(el.textContent.includes('tubax078@gmail.com')&&proMap[d])el.textContent=proMap[d];});const g={English:{'Kurumsal Teklif & İhale Dosyası Motoru':'Enterprise Proposal & Tender Engine','15 saniyede PDF fiyat teklifi':'Multilingual PDF price quotes in 15 seconds.','Yeni Üyelik Oluştur':'Create Free Account (First 3 Quotes Free)','Fiyat İtirazı':'2. Price Objection & Negotiation Engine','İş Kabul':'3. Work Acceptance & Delivery Protocol','Yönetici PRO':'👑 Admin PRO Session Active (tubax078@gmail.com)'},Deutsch:{'Kurumsal Teklif & İhale Dosyası Motoru':'Angebots- & Ausschreibungsmotor','Yeni Üyelik Oluştur':'Kostenloses Konto','Fiyat İtirazı':'2. Preiseinwand-Assistent','İş Kabul':'3. Leistungsprotokoll','Yönetici PRO':'👑 Admin PRO-Sitzung aktiv (tubax078@gmail.com)'},Français:{'Kurumsal Teklif & İhale Dosyası Motoru':'Moteur de Devis','Yeni Üyelik Oluştur':'Créer un compte','Fiyat İtirazı':'2. Gestion des Objections','İş Kabul':'3. Protocole de Livraison','Yönetici PRO':'👑 Session PRO active (tubax078@gmail.com)'},Italiano:{'Kurumsal Teklif & İhale Dosyası Motoru':'Motore di Preventivi','Yeni Üyelik Oluştur':'Crea account','Fiyat İtirazı':'2. Gestione Obiezioni','İş Kabul':'3. Protocollo di Consegna','Yönetici PRO':'👑 Sessione PRO attiva (tubax078@gmail.com)'},Русский:{'Kurumsal Teklif & İhale Dosyası Motoru':'Генератор КП','Yeni Üyelik Oluştur':'Создать аккаунт','Fiyat İtirazı':'2. Работа с возражениями','İş Kabul':'3. Протокол сдачи','Yönetici PRO':'👑 Активна PRO-сессия (tubax078@gmail.com)'},العربية:{'Kurumsal Teklif & İhale Dosyası Motoru':'محرك عروض الأسعار','Yeni Üyelik Oluştur':'إنشاء حساب مجاني','Fiyat İtirazı':'2. الرد على الاعتراضات','İş Kabul':'3. بروتوكول التسليم','Yönetici PRO':'👑 جلسة المدير نشطة (tubax078@gmail.com)'}}[d]||{};document.querySelectorAll('h1,p,strong,button').forEach(el=>{if(!el.dataset.o)el.dataset.o=el.textContent.trim();let v=el.dataset.o;for(const k in g){if(v.includes(k))v=(k.includes('Motoru')?'🏛️ TeklifAI Pro — ':'')+g[k];}el.textContent=v;});const xF={Français:{'Ajanslar':'Devis PDF en 15s.','Kurumsal E-posta':'E-mail','Şifre':'Mot de passe','1. Kurumsal Teklif':'1. Devis & PDF','Teklif Başlığı':'Titre du devis','Yapılacak İşin Kapsamı':'Périmètre des travaux','Fiyat Kalemleri':'Détail des prix','Anahtar Teslim':'ex. Rénovation bureau','120 m':'ex. 120 m² peinture','Malzeme:':'ex. Matériaux: 8 500 €'},Italiano:{'Ajanslar':'Preventivi PDF in 15s.','Kurumsal E-posta':'Email aziendale','Şifre':'Password','1. Kurumsal Teklif':'1. Preventivo & PDF','Teklif Başlığı':'Titolo del preventivo','Yapılacak İşin Kapsamı':'Descrizione dei lavori','Fiyat Kalemleri':'Voci di prezzo','Anahtar Teslim':'es. Ristrutturazione ufficio','120 m':'es. 120 mq tinteggiatura','Malzeme:':'es. Materiali: 8.500 €'},Русский:{'Ajanslar':'PDF-сметы за 15 сек.','Kurumsal E-posta':'Рабочий Email','Şifre':'Пароль','1. Kurumsal Teklif':'1. КП и PDF','Teklif Başlığı':'Заголовок предложения','Yapılacak İşin Kapsamı':'Объем работ','Fiyat Kalemleri':'Смета и сумма','Anahtar Teslim':'Напр: Ремонт офиса','120 m':'Напр: 120 м² покраска','Malzeme:':'Напр: Материалы: 85 000 ₽'},العربية:{'Ajanslar':'عروض PDF في 15 ثانية.','Kurumsal E-posta':'البريد الإلكتروني','Şifre':'كلمة المرور','1. Kurumsal Teklif':'1. منشئ عروض الأسعار وPDF','Teklif Başlığı':'عنوان العرض','Yapılacak İşin Kapsamı':'نطاق العمل','Fiyat Kalemleri':'تفاصيل الأسعار','Anahtar Teslim':'مثال: تجديد مكتب','120 m':'مثال: 120 متر مربع','Malzeme:':'مثال: المواد: 8,500 $'}}[d]||{};const allM=Object.assign({},typeof xM!=='undefined'?xM:{},xF);document.querySelectorAll('p,span,button,label').forEach(e=>{if(e.dataset.z===undefined&&e.children.length===0)e.dataset.z=e.textContent.trim();if(e.dataset.z){let v=e.dataset.z;for(const k in allM)if(v.includes(k))v=allM[k];e.textContent=v;}});document.querySelectorAll('input,textarea').forEach(e=>{if(e.dataset.y===undefined&&e.placeholder)e.dataset.y=e.placeholder;if(e.dataset.y){let v=e.dataset.y;for(const k in allM)if(v.includes(k))v=allM[k];e.placeholder=v;}});return [d];}"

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
