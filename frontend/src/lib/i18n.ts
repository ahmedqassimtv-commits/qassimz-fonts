import type { Lang } from "./types";

export interface Strings {
  appName: string;
  tagline: string;
  searchPlaceholder: string;
  searchInLibrary: string;
  viewRows: string;
  viewGrid: string;
  searchHint: string;
  tabs: { cloud: string; local: string; collections: string };
  navTitle: string;
  filtersTitle: string;
  filters: { all: string; ar: string; en: string; installed: string; notInstalled: string };
  specimenLabel: string;
  specimenPlaceholder: string;
  size: string;
  fontsWord: string;
  fontsCount: (n: number) => string;
  hiddenSystem: (n: number) => string;
  scanning: string;
  rescan: string;
  install: string;
  installed: string;
  installing: string;
  upload: string;
  preview: string;
  reveal: string;
  removeFromCloud: string;
  emptyTitle: string;
  emptyBody: string;
  emptySearchTitle: string;
  emptySearchBody: string;
  cloudTitle: string;
  cloudBody: string;
  cloudCta: string;
  collectionsTitle: string;
  collectionsBody: string;
  collectionsCta: string;
  account: string;
  notConnected: string;
  connect: string;
  storage: string;
  localOnly: string;
  footerScan: string;
  previewTitle: string;
  previewSizes: string;
  filePath: string;
  fileSize: string;
  fileHash: string;
  language: string;
  weight: string;
  style: string;
  faces: string;
  close: string;
  palettePlaceholder: string;
  paletteFonts: string;
  paletteCommands: string;
  commandRescan: string;
  commandTheme: string;
  commandLang: string;
  commandSystemFonts: string;
  commandCloud: string;
  noResults: string;
  toastInstalled: string;
  toastInstallFailed: string;
  toastRescanned: string;
  toastSaved: string;
  errorLoad: string;
  retry: string;
  cancel: string;
  cloudConnectTitle: string;
  cloudConnectBody: string;
  cloudUrl: string;
  cloudAnon: string;
  cloudSave: string;
  cloudSettings: string;
  cloudEmail: string;
  cloudPassword: string;
  cloudSignIn: string;
  cloudSignUp: string;
  cloudSignedIn: string;
  cloudSignOut: string;
  cloudSyncNext: string;
  cloudWorking: string;
  cloudConfirmEmail: string;
  cloudMemoryOnly: string;
  cloudErrors: Record<string, string>;
  systemFont: string;
  arFont: string;
  enFont: string;
  bothFont: string;
  shortcuts: string;
  minimize: string;
  maximize: string;
  closeWindow: string;
  languageSwitch: string;
  themeSwitch: string;
  sync: string;
  syncing: string;
  syncNeedSignIn: string;
  syncDone: string;
  uploadToAccount: string;
  uninstall: string;
  installedBadge: string;
  licenseTitle: string;
  licenseDesigner: string;
  licensePublisher: string;
  licenseCopyright: string;
  licenseOpen: string;
  licenseNone: string;
  technicalDetails: string;
  licenseBadges: Record<"ofl" | "free" | "copyrighted" | "unknown", string>;
}

const ar: Strings = {
  appName: "QASSIMZ FONTs",
  tagline: "مدير ومزامن الخطوط",
  searchPlaceholder: "ابحث عن خط، وزن، أو ملف…",
  searchInLibrary: "ابحث في مكتبتك…",
  viewRows: "صفوف تحريرية",
  viewGrid: "شبكة بطاقات",
  searchHint: "Ctrl+K",
  tabs: { cloud: "الخطوط", local: "على جهازي", collections: "المجموعات" },
  navTitle: "المكتبة",
  filtersTitle: "التصفية",
  filters: { all: "الكل", ar: "عربي", en: "لاتيني", installed: "مثبت", notInstalled: "غير مثبت" },
  specimenLabel: "المعاينة الحية",
  specimenPlaceholder: "اكتب أي جملة عربية أو إنجليزية…",
  size: "الحجم",
  fontsWord: "خط",
  fontsCount: (n) => `${n.toLocaleString("en-US")} خط`,
  hiddenSystem: (n) => `${n.toLocaleString("en-US")} خط نظام مخفي`,
  scanning: "جارٍ الفحص…",
  rescan: "إعادة الفحص",
  install: "تثبيت",
  installed: "مثبت",
  installing: "جارٍ التثبيت…",
  upload: "رفع للسحابة",
  preview: "معاينة تفصيلية",
  reveal: "فتح ملف الخط",
  removeFromCloud: "حذف من السحابة",
  emptyTitle: "لا توجد خطوط هنا بعد",
  emptyBody: "أضف مجلد خطوط أو أعد الفحص لبدء بناء مكتبتك.",
  emptySearchTitle: "لا نتائج مطابقة",
  emptySearchBody: "جرّب كلمة بحث أخرى أو أزل الفلاتر.",
  cloudTitle: "السحابة فارغة",
  cloudBody: "سجّل الدخول بحساب QASSIMZ لمزامنة خطوطك بين أجهزتك.",
  cloudCta: "تسجيل الدخول",
  collectionsTitle: "ابدأ مجموعتك الأولى",
  collectionsBody: "اجمع خطوط اليوتيوب أو العناوين في مجموعات ملوّنة.",
  collectionsCta: "مجموعة جديدة",
  account: "الحساب",
  notConnected: "غير متصل",
  connect: "اتصال",
  storage: "المساحة",
  localOnly: "محلي فقط",
  footerScan: "آخر فحص",
  previewTitle: "معاينة الخط",
  previewSizes: "أحجام المعاينة",
  filePath: "المسار",
  fileSize: "الحجم",
  fileHash: "SHA-256",
  language: "اللغة",
  weight: "الوزن",
  style: "النمط",
  faces: "الأوجه",
  close: "إغلاق",
  palettePlaceholder: "ابحث أو نفّذ أمراً…",
  paletteFonts: "الخطوط",
  paletteCommands: "أوامر",
  commandRescan: "إعادة فحص الخطوط",
  commandTheme: "تبديل السمة",
  commandLang: "تبديل اللغة",
  commandSystemFonts: "إظهار خطوط النظام",
  commandCloud: "الانتقال إلى سحابتي",
  noResults: "لا نتائج",
  toastInstalled: "تم تثبيت الخط",
  toastInstallFailed: "تعذّر تثبيت الخط",
  toastRescanned: "تم تحديث قائمة الخطوط",
  toastSaved: "تم الحفظ",
  errorLoad: "تعذّر تحميل الخطوط",
  retry: "إعادة المحاولة",
  cancel: "إلغاء",
  cloudConnectTitle: "اربط حسابك السحابي",
  cloudConnectBody: "الصق رابط المشروع والمفتاح العام (anon) من لوحة Supabase، مرة واحدة على هذا الجهاز.",
  cloudUrl: "رابط المشروع",
  cloudAnon: "المفتاح العام anon",
  cloudSave: "حفظ",
  cloudSettings: "إعدادات الاتصال",
  cloudEmail: "البريد الإلكتروني",
  cloudPassword: "كلمة المرور",
  cloudSignIn: "تسجيل الدخول",
  cloudSignUp: "إنشاء حساب",
  cloudSignedIn: "تم تسجيل الدخول",
  cloudSignOut: "تسجيل الخروج",
  cloudSyncNext: "مزامنة الخطوط بين أجهزتك جاية في الخطوة الجاية.",
  cloudWorking: "جارٍ الاتصال…",
  cloudConfirmEmail: "اتعمل الحساب. افتح إيميلك وأكّد العنوان، وبعدها سجّل الدخول.",
  cloudMemoryOnly: "الجلسة محفوظة في الذاكرة فقط على هذا النظام، وهتتمسح لما تقفل التطبيق.",
  cloudErrors: {
    invalid_credentials: "البريد أو كلمة المرور غير صحيحة.",
    email_not_confirmed: "لازم تأكّد بريدك أول، شوف الإيميل اللي وصلك.",
    user_exists: "فيه حساب بالبريد ده بالفعل، سجّل الدخول بدل ما تنشئ حساب.",
    weak_password: "كلمة المرور لازم 6 حروف على الأقل.",
    rate_limited: "محاولات كتير في وقت قصير، استنى دقيقة وجرّب تاني.",
    invalid_input: "راجع البريد الإلكتروني.",
    not_configured: "اربط المشروع الأول من إعدادات الاتصال.",
    bad_config: "رابط المشروع أو المفتاح غير صحيح.",
    network: "مش قادر أوصل للسحابة، اتأكد من الإنترنت.",
    cloud_unavailable: "خدمة السحابة مش متاحة دلوقتي، جرّب بعد شوية.",
    bad_response: "رد غير متوقع من السحابة.",
    cloud_error: "حصل خطأ في الاتصال بالسحابة.",
  },
  systemFont: "نظام",
  arFont: "عربي",
  enFont: "إنجليزي",
  bothFont: "عربي + إنجليزي",
  shortcuts: "اختصارات",
  minimize: "تصغير",
  maximize: "تكبير",
  closeWindow: "إغلاق",
  languageSwitch: "تغيير اللغة",
  themeSwitch: "تغيير السمة",
  sync: "مزامنة خطوطي",
  syncing: "جارٍ المزامنة…",
  syncNeedSignIn: "سجّل الدخول أولاً لمزامنة خطوطك",
  syncDone: "تمت مزامنة خطوطك",
  uploadToAccount: "رفع للحساب",
  uninstall: "إلغاء التثبيت",
  installedBadge: "مثبت ✓",
  licenseTitle: "الحقوق والترخيص",
  licenseDesigner: "المصمم",
  licensePublisher: "الناشر",
  licenseCopyright: "الحقوق",
  licenseOpen: "فتح رابط الترخيص",
  licenseNone: "لا يوجد نص ترخيص داخل الملف",
  technicalDetails: "تفاصيل تقنية",
  licenseBadges: { ofl: "OFL", free: "ترخيص حر", copyrighted: "حقوق محفوظة", unknown: "غير محدد" },
};

const en: Strings = {
  appName: "QASSIMZ FONTs",
  tagline: "Font manager & cloud sync",
  searchPlaceholder: "Search family, weight, or file…",
  searchInLibrary: "Search your library…",
  viewRows: "Editorial rows",
  viewGrid: "Card grid",
  searchHint: "Ctrl+K",
  tabs: { cloud: "Fonts", local: "This PC", collections: "Collections" },
  navTitle: "Library",
  filtersTitle: "Filter",
  filters: { all: "All", ar: "Arabic", en: "Latin", installed: "Installed", notInstalled: "Not installed" },
  specimenLabel: "Live specimen",
  specimenPlaceholder: "Type any Arabic or English sentence…",
  size: "Size",
  fontsWord: "fonts",
  fontsCount: (n) => `${n.toLocaleString("en-US")} fonts`,
  hiddenSystem: (n) => `${n.toLocaleString("en-US")} system fonts hidden`,
  scanning: "Scanning…",
  rescan: "Rescan",
  install: "Install",
  installed: "Installed",
  installing: "Installing…",
  upload: "Upload",
  preview: "Preview",
  reveal: "Open file",
  removeFromCloud: "Remove from cloud",
  emptyTitle: "No fonts here yet",
  emptyBody: "Add a font folder or rescan to build your library.",
  emptySearchTitle: "Nothing matches",
  emptySearchBody: "Try another search term or clear the filters.",
  cloudTitle: "Your cloud is empty",
  cloudBody: "Sign in with your QASSIMZ account to sync fonts across devices.",
  cloudCta: "Sign in",
  collectionsTitle: "Start your first collection",
  collectionsBody: "Group YouTube and title fonts into color-coded collections.",
  collectionsCta: "New collection",
  account: "Account",
  notConnected: "Not connected",
  connect: "Connect",
  storage: "Storage",
  localOnly: "Local only",
  footerScan: "Last scan",
  previewTitle: "Font preview",
  previewSizes: "Preview sizes",
  filePath: "Path",
  fileSize: "Size",
  fileHash: "SHA-256",
  language: "Language",
  weight: "Weight",
  style: "Style",
  faces: "Faces",
  close: "Close",
  palettePlaceholder: "Search fonts or run a command…",
  paletteFonts: "Fonts",
  paletteCommands: "Commands",
  commandRescan: "Rescan fonts",
  commandTheme: "Toggle theme",
  commandLang: "Switch language",
  commandSystemFonts: "Show system fonts",
  commandCloud: "Go to My Cloud",
  noResults: "No results",
  toastInstalled: "Font installed",
  toastInstallFailed: "Could not install the font",
  toastRescanned: "Font list refreshed",
  toastSaved: "Saved",
  errorLoad: "Could not load fonts",
  retry: "Retry",
  cancel: "Cancel",
  cloudConnectTitle: "Connect your cloud account",
  cloudConnectBody: "Paste the project URL and the public anon key from your Supabase dashboard. Once per device.",
  cloudUrl: "Project URL",
  cloudAnon: "Anon key",
  cloudSave: "Save",
  cloudSettings: "Connection settings",
  cloudEmail: "Email",
  cloudPassword: "Password",
  cloudSignIn: "Sign in",
  cloudSignUp: "Create account",
  cloudSignedIn: "Signed in",
  cloudSignOut: "Sign out",
  cloudSyncNext: "Font sync between your devices arrives in the next step.",
  cloudWorking: "Working…",
  cloudConfirmEmail: "Account created. Open your email, confirm the address, then sign in.",
  cloudMemoryOnly: "This system keeps the session in memory only; it clears when the app closes.",
  cloudErrors: {
    invalid_credentials: "Email or password is wrong.",
    email_not_confirmed: "Confirm your email first, check your inbox.",
    user_exists: "An account with that email exists - sign in instead.",
    weak_password: "The password needs at least 6 characters.",
    rate_limited: "Too many attempts, wait a minute and try again.",
    invalid_input: "Check the email address.",
    not_configured: "Connect the project first in connection settings.",
    bad_config: "The project URL or key is not valid.",
    network: "Cannot reach the cloud, check the connection.",
    cloud_unavailable: "The cloud service is unavailable right now, try again later.",
    bad_response: "Unexpected answer from the cloud.",
    cloud_error: "Something went wrong talking to the cloud.",
  },
  systemFont: "System",
  arFont: "Arabic",
  enFont: "Latin",
  bothFont: "Arabic + Latin",
  shortcuts: "Shortcuts",
  minimize: "Minimize",
  maximize: "Maximize",
  closeWindow: "Close",
  languageSwitch: "Switch language",
  themeSwitch: "Switch theme",
  sync: "Sync to Account",
  syncing: "Syncing…",
  syncNeedSignIn: "Sign in first to sync your fonts",
  syncDone: "Fonts synced",
  uploadToAccount: "Upload to account",
  uninstall: "Uninstall",
  installedBadge: "Installed ✓",
  licenseTitle: "License & Rights",
  licenseDesigner: "Designer",
  licensePublisher: "Publisher",
  licenseCopyright: "Copyright",
  licenseOpen: "Open license URL",
  licenseNone: "No license text in this file",
  technicalDetails: "Technical details",
  licenseBadges: { ofl: "OFL", free: "Free license", copyrighted: "All rights reserved", unknown: "Unspecified" },
};

export const dictionaries: Record<Lang, Strings> = { ar, en };

export function strings(lang: Lang): Strings {
  return dictionaries[lang] ?? ar;
}
