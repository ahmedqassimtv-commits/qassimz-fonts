# QASSIMZ FONTs — هيكل المشروع وخطة التنفيذ

مدير ومزامن خطوط سطح مكتب لمنظومة QASSIMZ: Python 3.12 + PyWebView + React 19 + TypeScript + Tailwind v4.
الهوية: Editorial Monochrome Ink (حبر `#0C0C0E` / ورق دافئ `#F7F6F2`) + لمسة قاسمز العنبرية `#F59E0B` فقط، شعار `ف` بإطار رفيع، شريط علوي 48px بتبويبات في المنتصف بدون شريط جانبي، دعم RTL/LTR وDark/Light.

## 1. هيكل المجلدات

```
qassimz-fonts/
├─ app/                        نواة البايثون
│  ├─ __init__.py              اسم/إصدار/هوية التطبيق
│  ├─ paths.py                 مسارات %LOCALAPPDATA%\QASSIMZ\FONTs
│  ├─ atomic.py                atomic_write_json / read_json (fsync + os.replace)
│  ├─ dpapi.py                 CryptProtectData / CryptUnprotectData عبر ctypes
│  ├─ auth_store.py            تخزين جلسة Supabase مشفّرة (ذاكرة فقط بلا DPAPI)
│  ├─ logging_setup.py         سجل دوّار + فلتر يخفي التوكنات والمفاتيح
│  ├─ config.py                إعدادات محفوظة مع تحقق وتنقية
│  ├─ font_scanner.py          قراءة العائلة/الوزن/اللغة + SHA-256 + استبعاد خطوط ويندوز
│  ├─ font_installer.py        تثبيت بلا Admin + WM_FONTCHANGE
│  ├─ server.py                خادم 127.0.0.1 محصّن + /font-file/<sha256>
│  └─ main.py                  نافذة PyWebView + Mica + Single Instance + Tray
├─ frontend/                   الواجهة (React 19 + TS + Tailwind v4)
│  ├─ index.html, vite.config.ts, tsconfig.json, package.json
│  ├─ src/
│  │  ├─ main.tsx, App.tsx, index.css, tokens.css
│  │  ├─ components/  Titlebar · SpecimenControlDock · VirtualFontList · FontRow · AccountPopover
│  │  │               PreviewSheet · CommandPalette · Toasts · EmptyState
│  │  └─ lib/         api.ts · i18n.ts · types.ts · format.ts · fonts.ts
│  └─ dist/                    بناء الإنتاج (يخدمه app/server.py)
├─ tests/                      62 اختبار unittest
├─ docs/screenshots/           لقطات الواجهة (داكن/فاتح، عربي/إنجليزي، معاينة، لوحة أوامر)
├─ assets/icon.svg             شارة Fn
├─ requirements.txt, README.md, PLAN.md
```

## 2. الخطة على 4 مراحل

### المرحلة 1 — النواة والواجهة الأساسية (منفّذة الآن)
- `font_scanner.py`: فحص `C:\Windows\Fonts` و`%LOCALAPPDATA%\Microsoft\Windows\Fonts`، قراءة `family_name` / `style_name` / `weight_class` / `is_italic` من `name` و`OS/2`، وتحديد اللغة من نطاقات `cmap` العربية (`0x0600–0x06FF` + Presentation Forms)، وSHA-256 لكل ملف، وقائمة استبعاد لخطوط ويندوز الافتراضية (مفعّلة افتراضيًا مع خيار إظهارها)، وكاش JSON لتسريع الفحص.
- `font_installer.py`: نسخ إلى مجلد خطوط المستخدم + تسجيل في `HKCU\...\Fonts` + `AddFontResourceW` + بث `WM_FONTCHANGE` (بدون UAC)، مع تحقق SHA-256 قبل التثبيت (Fail-Closed) وإلغاء تثبيت لا يمس خطوط النظام.
- `server.py`: ربط على `127.0.0.1` فقط، توكن جلسة `secrets.token_urlsafe(16)`، قائمة `ALLOWED` صريحة، `MAX_BODY = 64 KB`، فحص `Host` (ضد DNS rebinding)، فحص `Origin` للـ POST، رؤوس CSP / nosniff / DENY / no-referrer، حماية path traversal، و`/font-file/<sha256>` ببث آمن لمعاينة `@font-face`.
- الواجهة: Titlebar (48px، بحث Ctrl+K، مؤشر الحالة، تبديل السمة واللغة، أزرار ويندوز 46×48)، SpecimenBar (معاينة حية + حجم 16–72 + فلاتر)، VirtualFontList (`@tanstack/react-virtual` مع الجملة التجريبية بكل خط فعليًا)، Sidebar، معاينة تفصيلية، لوحة أوامر `cmdk`، خلفية طباعية Canvas، RTL/LTR وDark/Light وMica.
- التحقق: `tsc --noEmit` ✅ · `vite build` ✅ · `unittest` 62/62 ✅.

### المرحلة 2 — المصادقة والمزامنة السحابية
- `supabase_sync.py`: تسجيل دخول (إيميل/كلمة مرور) عبر Supabase Auth، `sync_up` للخطوط غير الموجودة سحابيًا، `list_cloud_fonts`، `install_font` / `install_all` مع تحقق إلزامي من SHA-256 بعد التنزيل.
- تخزين `access_token` / `refresh_token` بـ DPAPI + `atomic_write_json` (منفّذ في `auth_store.py`)، وتجديد تلقائي للتوكن.
- رفع/تنزيل إلى bucket `user-fonts/{user_id}/{sha256}{ext}`، وتطبيق `fonts_schema_v2.sql` (RLS المُصلحة + سياسات التخزين) على مشروع Supabase تجريبي أولًا.
- واجهة: تبويب «سحابتي»، بطاقة الحساب (الإيميل + شريط المساحة)، تقدم الرفع، وإدارة الحذف السحابي.

### المرحلة 3 — المجموعات والتنظيم
- جدولَا `collections` و`collection_fonts`، مجموعات ملوّنة (خطوط يوتيوب / عناوين)، إضافة سحب وإفلات، ترتيب مخصص.
- تحسينات: تحديد متعدد، تنقل كامل بلوحة المفاتيح، سحب ملفات `.ttf/.otf` إلى النافذة للتثبيت، إحصائيات استخدام، وتصدير قائمة الخطوط.

### المرحلة 4 — التغليف والتحديث والإصدار
- PyInstaller (One-file) + Inno Setup (`Setup.exe`) + نسخة Portable، أيقونة `Fn`، وأول تشغيل (Onboarding).
- GitHub Actions على `windows-latest`: `npm --prefix frontend run build` + `unittest` + بناء المثبّت ورفعه إلى Releases مع `vX.Y.Z`، وتحديث تلقائي من الـ Releases مع تحقق التوقيع وSHA-256.
- توقيع الكود (Authenticode) عبر سر في CI، وسجل أخطاء محلي بدون أي بيانات شخصية.

## 3. ملاحظات أمنية مطبّقة في المرحلة 1
- لا يُكتب أي توكن أو مفتاح على القرص بشكل نصي صريح؛ وبدون DPAPI تبقى الجلسة في الذاكرة فقط.
- سجل `qassimz-fonts.log` يمر عبر فلتر يحجب التوكنات ومفاتيح `AIza…` و`sk-…`.
- كل مسارات الـ POST في قائمة بيضاء، وأي مسار آخر يُرفض قبل قراءة الجسم.
- `MAX_BODY` 64KB يمنع أي محاولة إغراق، و`Content-Type` يجب أن يكون `application/json`.
