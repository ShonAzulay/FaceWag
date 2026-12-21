// All participant-facing text, in Hebrew (default) and English.
// To add a language: add a block below with the same keys and a `dir`.

const STRINGS = {
  he: {
    dir: "rtl",
    langName: "עברית",
    switchTo: "English",
    title: "מחקר: זיהוי רגשות של כלבים",
    placeholderBanner: "גרסת פיתוח: התמונות הן תמונות דוגמה ולא תמונות אמיתיות.",
    mouseBanner: "מצב בדיקה: המבט מדומה לפי העכבר.",
    next: "המשך",
    back: "חזרה",
    start: "התחלה",
    retry: "ניסיון חוזר",
    withdraw: "הפסקת השתתפות ומחיקת הנתונים שלי",
    withdrawConfirm: "להפסיק את ההשתתפות? כל הנתונים שנאספו ממך יימחקו.",
    errorGeneric: "משהו השתבש. בדקו את החיבור לאינטרנט ונסו שוב.",
    errorReload: "יש בעיה בהמשך המפגש. רעננו את הדף כדי להתחיל מחדש.",

    welcomeTitle: "ברוכים הבאים",
    welcomeBody: [
      "במחקר הזה תראו תמונות של פנים של כלבים, ותחליטו לגבי כל תמונה אם הכלב במצב רגשי חיובי או שלילי.",
      "בזמן הצפייה, מצלמת המחשב תעקוב אחרי המקום שאליו אתם מסתכלים על המסך.",
      "הווידאו מעובד רק במחשב שלכם ולא נשלח לשום מקום. נשמרות רק נקודות על המסך.",
      "הניסוי נמשך בערך 20 דקות. צריך מחשב עם מצלמה, בדפדפן Chrome, Edge או Firefox, בחדר מואר.",
    ],
    reqCamera: "מצלמת רשת",
    reqDesktop: "מחשב נייח או נייד, לא טלפון",
    reqLight: "תאורה טובה על הפנים, בלי חלון מאחוריכם",
    mobileBlocked: "הניסוי לא מתאים לטלפון או לטאבלט. היכנסו מהמחשב.",

    consentTitle: "טופס הסכמה",
    consentDraft: "טיוטה: הנוסח הסופי ייקבע לפי אישור ועדת האתיקה.",
    consentBody: [
      "מטרת המחקר: להבין לאן אנשים מסתכלים כשהם מזהים רגשות של כלבים, ולהשוות זאת למודל ממוחשב.",
      "ההשתתפות מרצון. אפשר להפסיק בכל רגע בלי לתת סיבה, בכפתור שבתחתית המסך. אם תפסיקו, הנתונים שלכם יימחקו.",
      "בסוף הניסוי תקבלו קוד אישי. איתו תוכלו למחוק את הנתונים שלכם גם אחרי שהניסוי נגמר.",
      "מה נשמר: נקודות המבט על המסך, התשובות שלכם, נתוני רקע כמו טווח גיל ומקצוע, ופרטים טכניים על המסך והדפדפן. הגיל ושנות הניסיון נשמרים רק כטווח, לא כמספר מדויק.",
      "מה לא נשמר: שם, מייל, כתובת IP, תמונות או וידאו שלכם.",
      "הנתונים נשמרים בצורה אנונימית ומשמשים למחקר בלבד.",
    ],
    consentAgree: "קראתי, אני מעל גיל 18, ואני מסכים או מסכימה להשתתף",

    demoTitle: "כמה שאלות עליכם",
    age: "גיל",
    gender: "מגדר",
    gender_female: "אישה",
    gender_male: "גבר",
    gender_other: "אחר",
    gender_prefer_not: "מעדיף או מעדיפה לא לענות",
    dogOwner: "האם יש או היה לכם כלב?",
    dog_current: "יש לי כלב כיום",
    dog_past: "היה לי כלב בעבר",
    dog_never: "אף פעם לא היה לי כלב",
    labrador: "האם יש או היה לכם לברדור?",
    yes: "כן",
    no: "לא",
    profession: "האם אתם עובדים עם כלבים באופן מקצועי?",
    prof_none: "לא",
    prof_veterinarian: "כן, וטרינר או וטרינרית",
    prof_trainer: "כן, מאלף או מאלפת כלבים",
    prof_other_dog_related: "כן, בתחום אחר שקשור לכלבים",
    years: "כמה שנים של עבודה פעילה בתחום?",
    bodyLanguage: "עד כמה אתם מכירים את שפת הגוף של כלבים?",
    bodyLanguage1: "בכלל לא",
    bodyLanguage5: "מכירים היטב",
    vision: "האם אתם מרכיבים משקפיים או עדשות כרגע?",
    vision_none: "לא",
    vision_glasses: "משקפיים",
    vision_lenses: "עדשות מגע",
    country: "מדינת מגורים (לא חובה)",
    required: "יש למלא את כל השדות המסומנים",

    screenTitle: "מדידת המסך",
    screenBody: "הניחו כרטיס בגודל של כרטיס אשראי על המסך, צמוד לפינה של המלבן. הזיזו את המחוון עד שהמלבן בגודל של הכרטיס בדיוק.",
    screenNoCard: "אין לי כרטיס בהישג יד",
    distanceBody: "שבו במרחק של יד מושטת מהמסך, בערך 60 ס״מ, ונסו לא לזוז במהלך הניסוי.",

    cameraTitle: "בדיקת מצלמה",
    cameraBody: "אשרו לדפדפן להשתמש במצלמה. הפנים שלכם צריכות להיות במרכז התמונה, בתוך המסגרת.",
    cameraWaiting: "מפעיל את המצלמה...",
    cameraLoading: "טוען את מערכת מעקב העיניים. זה עשוי לקחת כמה שניות.",
    cameraDenied: "אין גישה למצלמה. אשרו גישה בהגדרות הדפדפן ונסו שוב.",
    faceOk: "הפנים זוהו. אפשר להמשיך.",
    faceMissing: "הפנים לא מזוהות. התקרבו לאור והביטו ישר במסך.",

    fullscreenTitle: "מסך מלא",
    fullscreenBody: "הניסוי רץ במסך מלא. סגרו חלונות והתראות אחרים, ואל תעברו לחלון אחר עד הסוף.",
    fullscreenEnter: "מעבר למסך מלא",
    fullscreenLost: "יצאתם ממסך מלא. לחצו כדי לחזור ולהמשיך.",

    calibTitle: "כיול",
    calibBody: "יופיעו נקודות על המסך. הסתכלו על כל נקודה ולחצו עליה 5 פעמים, תוך כדי שאתם ממשיכים להסתכל עליה.",
    calibProgress: "נקודה {n} מתוך {total}",
    validTitle: "בדיקת דיוק",
    validBody: "עכשיו יופיעו כמה נקודות. רק הסתכלו על כל נקודה עד שהיא נעלמת, בלי ללחוץ.",
    driftTitle: "בדיקה קצרה",
    driftBody: "בדיקת דיוק קצרה: הסתכלו על הנקודות עד שהן נעלמות.",
    validFail: "הדיוק לא מספיק. נכייל שוב. כדאי לשפר את התאורה ולשבת יציב.",
    validFailLeft: "נשארו {n} ניסיונות.",

    instrTitle: "הוראות הניסוי",
    instrBody: [
      "בכל פעם יופיע צלב במרכז המסך. הסתכלו עליו.",
      "אחריו תופיע תמונה של פני כלב לכמה שניות. הסתכלו עליה בחופשיות.",
      "אחרי התמונה תענו: מה לדעתכם המצב הרגשי של הכלב, חיובי או שלילי?",
      "אחר כך תדרגו כמה אתם בטוחים, ותסמנו על אילו חלקים בפנים הסתמכתם.",
      "בהתחלה יהיה אימון קצר, מסומן במילה \"אימון\". התשובות באימון לא נשמרות.",
    ],
    instrHard: "התמונות קשות. ענו לפי האינטואיציה, אין צורך להתעמק.",
    questionState: "מה לדעתך המצב הרגשי של הכלב?",
    statePositive: "חיובי",
    stateNegative: "שלילי",
    confidence: "כמה אתם בטוחים?",
    conf1: "בכלל לא",
    conf5: "בטוח לגמרי",
    selfReport: "על אילו חלקים בפנים הסתמכתם? אפשר לבחור כמה",
    aoi_eyes: "עיניים",
    aoi_ears: "אוזניים",
    aoi_forehead: "מצח",
    aoi_nose_mouth: "אף ופה",
    aoi_whole_face: "הפנים כולן",
    aoi_other: "משהו אחר",
    trialProgress: "תמונה {n} מתוך {total}",
    practiceProgress: "אימון: תמונה {n} מתוך {total}",
    practiceDoneTitle: "סוף האימון",
    practiceDoneBody: "עכשיו מתחיל הניסוי עצמו. מכאן התשובות נשמרות.",
    breakTitle: "הפסקה קצרה",
    breakBody: "אפשר לנוח רגע. כשתהיו מוכנים, שבו באותה תנוחה ולחצו להמשך.",

    openTitle: "שתי שאלות לסיום",
    openBody: "אפשר לענות בכמה מילים, ואפשר גם להשאיר ריק.",
    openHint: "אל תכתבו שמות או פרטים שיכולים לזהות אתכם או אנשים אחרים.",
    openPositive: "מה לדעתכם מעיד על מצב חיובי של כלב?",
    openNegative: "מה לדעתכם מעיד על מצב שלילי של כלב?",

    doneTitle: "תודה רבה!",
    doneBody: "סיימתם את הניסוי. המצלמה כבויה. אפשר לסגור את החלון.",
    excludedTitle: "תודה על ההשתתפות",
    excludedBody: "לא הצלחנו להגיע לדיוק מספיק של מעקב העיניים במחשב הזה, ולכן הניסוי הסתיים. זה קורה בגלל תאורה או מצלמה, ולא בגללכם.",
    ineligibleNote: "תודה. לפי התשובות, אינכם בקבוצות שהמחקר מחפש, אבל אפשר להמשיך אם תרצו.",
    withdrawnTitle: "ההשתתפות הופסקה",
    withdrawnBody: "הנתונים שלכם נמחקו. המצלמה כבויה. תודה.",

    progressLabel: "שלבי המחקר",
    step_welcome: "פתיחה",
    step_consent: "הסכמה",
    step_about: "עליכם",
    step_setup: "הכנה",
    step_calibration: "כיול",
    step_task: "ניסוי",
    step_done: "סיום",
    welcomeEyebrow: "מחקר אקדמי על רגשות של כלבים",
    chipTime: "כ־20 דקות",
    chipPrivate: "הווידאו לא יוצא מהמחשב",
    aoiHint: "לחצו על האזורים בשרטוט או ברשימה",

    codeTitle: "הקוד האישי שלכם",
    codeBody: "שמרו את הקוד. אם תרצו למחוק את הנתונים שלכם בעתיד, היכנסו לכתובת {url} והזינו אותו. אין לנו דרך אחרת לזהות אתכם.",
    copyCode: "העתקה",
    copied: "הועתק",
    withdrawLaterTitle: "מחיקת הנתונים שלי",
    withdrawLaterBody: "הזינו את הקוד האישי שקיבלתם בסוף הניסוי. כל הנתונים שנאספו מכם יימחקו.",
    deleteMyData: "מחיקת הנתונים",
    codeUnknown: "הקוד לא נמצא. בדקו שהקלדתם אותו נכון.",
    withdrawnByCodeBody: "הנתונים שלכם נמחקו. תודה.",
  },

  en: {
    dir: "ltr",
    langName: "English",
    switchTo: "עברית",
    title: "Study: recognizing emotions in dogs",
    placeholderBanner: "Development build: images are placeholders, not real stimuli.",
    mouseBanner: "Test mode: gaze is simulated from the mouse.",
    next: "Continue",
    back: "Back",
    start: "Start",
    retry: "Try again",
    withdraw: "Stop participating and delete my data",
    withdrawConfirm: "Stop participating? All data collected from you will be deleted.",
    errorGeneric: "Something went wrong. Check your internet connection and try again.",
    errorReload: "The session cannot continue. Reload the page to start again.",

    welcomeTitle: "Welcome",
    welcomeBody: [
      "In this study you will see photos of dogs' faces and decide, for each photo, whether the dog is in a positive or a negative emotional state.",
      "While you look, your computer's camera will track where on the screen you are looking.",
      "The video is processed only on your computer and is never sent anywhere. Only points on the screen are saved.",
      "The study takes about 20 minutes. You need a computer with a webcam, Chrome, Edge or Firefox, and a well-lit room.",
    ],
    reqCamera: "A webcam",
    reqDesktop: "A desktop or laptop, not a phone",
    reqLight: "Good light on your face, no window behind you",
    mobileBlocked: "This study does not work on phones or tablets. Please use a computer.",

    consentTitle: "Consent form",
    consentDraft: "Draft: the final wording depends on ethics committee approval.",
    consentBody: [
      "Purpose: to understand where people look when they recognize dogs' emotions, and to compare this with a computer model.",
      "Participation is voluntary. You can stop at any time without giving a reason, using the button at the bottom of the screen. If you stop, your data is deleted.",
      "At the end you will get a personal code. With it you can delete your data even after the study is over.",
      "What is saved: gaze points on the screen, your answers, background information such as age range and profession, and technical details about your screen and browser. Age and years of experience are saved only as ranges, not exact numbers.",
      "What is not saved: your name, e-mail, IP address, photos or video of you.",
      "Data is stored anonymously and used for research only.",
    ],
    consentAgree: "I have read this, I am over 18, and I agree to take part",

    demoTitle: "A few questions about you",
    age: "Age",
    gender: "Gender",
    gender_female: "Female",
    gender_male: "Male",
    gender_other: "Other",
    gender_prefer_not: "Prefer not to say",
    dogOwner: "Do you have, or have you had, a dog?",
    dog_current: "I have a dog now",
    dog_past: "I had a dog in the past",
    dog_never: "I have never had a dog",
    labrador: "Do you have, or have you had, a Labrador?",
    yes: "Yes",
    no: "No",
    profession: "Do you work with dogs professionally?",
    prof_none: "No",
    prof_veterinarian: "Yes, as a veterinarian",
    prof_trainer: "Yes, as a dog trainer",
    prof_other_dog_related: "Yes, in another dog-related role",
    years: "How many years of active work in this field?",
    bodyLanguage: "How familiar are you with dog body language?",
    bodyLanguage1: "Not at all",
    bodyLanguage5: "Very familiar",
    vision: "Are you wearing glasses or contact lenses now?",
    vision_none: "No",
    vision_glasses: "Glasses",
    vision_lenses: "Contact lenses",
    country: "Country of residence (optional)",
    required: "Please fill in all required fields",

    screenTitle: "Screen size",
    screenBody: "Hold a card the size of a credit card against the screen, aligned with the corner of the rectangle. Move the slider until the rectangle matches the card exactly.",
    screenNoCard: "I don't have a card at hand",
    distanceBody: "Sit at arm's length from the screen, about 60 cm, and try not to move during the study.",

    cameraTitle: "Camera check",
    cameraBody: "Allow the browser to use your camera. Your face should be centred in the picture, inside the frame.",
    cameraWaiting: "Starting the camera...",
    cameraLoading: "Loading the eye-tracking system. This may take a few seconds.",
    cameraDenied: "No camera access. Allow access in your browser settings and try again.",
    faceOk: "Face detected. You can continue.",
    faceMissing: "Face not detected. Move towards the light and look straight at the screen.",

    fullscreenTitle: "Full screen",
    fullscreenBody: "The study runs in full screen. Close other windows and notifications, and do not switch windows until the end.",
    fullscreenEnter: "Enter full screen",
    fullscreenLost: "You left full screen. Click to return and continue.",

    calibTitle: "Calibration",
    calibBody: "Dots will appear on the screen. Look at each dot and click it 5 times while you keep looking at it.",
    calibProgress: "Dot {n} of {total}",
    validTitle: "Accuracy check",
    validBody: "Now a few dots will appear. Just look at each dot until it disappears. Do not click.",
    driftTitle: "Quick check",
    driftBody: "A quick accuracy check: look at the dots until they disappear.",
    validFail: "Accuracy is not good enough. We will calibrate again. Better light and sitting still help.",
    validFailLeft: "{n} attempts left.",

    instrTitle: "Instructions",
    instrBody: [
      "Each time, a cross will appear in the centre of the screen. Look at it.",
      "Then a photo of a dog's face will appear for a few seconds. Look at it freely.",
      "After the photo, answer: what do you think the dog's emotional state is, positive or negative?",
      "Then rate how sure you are, and mark which parts of the face you relied on.",
      "First there is a short practice, marked \"Practice\". Practice answers are not saved.",
    ],
    instrHard: "The photos are difficult. Answer by intuition; there is no need to study them closely.",
    questionState: "What do you think is the dog's emotional state?",
    statePositive: "Positive",
    stateNegative: "Negative",
    confidence: "How sure are you?",
    conf1: "Not at all",
    conf5: "Completely sure",
    selfReport: "Which parts of the face did you rely on? Choose any",
    aoi_eyes: "Eyes",
    aoi_ears: "Ears",
    aoi_forehead: "Forehead",
    aoi_nose_mouth: "Nose and mouth",
    aoi_whole_face: "The whole face",
    aoi_other: "Something else",
    trialProgress: "Photo {n} of {total}",
    practiceProgress: "Practice: photo {n} of {total}",
    practiceDoneTitle: "End of practice",
    practiceDoneBody: "The study itself starts now. From here on, your answers are saved.",
    breakTitle: "Short break",
    breakBody: "Take a moment to rest. When you are ready, sit in the same position and continue.",

    openTitle: "Two last questions",
    openBody: "A few words are enough, and you may also leave them empty.",
    openHint: "Please do not write names or any details that could identify you or other people.",
    openPositive: "In your opinion, what indicates that a dog is in a positive state?",
    openNegative: "In your opinion, what indicates that a dog is in a negative state?",

    doneTitle: "Thank you!",
    doneBody: "You have finished the study. The camera is off. You can close this window.",
    excludedTitle: "Thank you for taking part",
    excludedBody: "We could not reach sufficient eye-tracking accuracy on this computer, so the study has ended. This is caused by lighting or the camera, not by you.",
    ineligibleNote: "Thank you. Based on your answers you are not in the groups this study is looking for, but you may continue if you wish.",
    withdrawnTitle: "Participation stopped",
    withdrawnBody: "Your data has been deleted. The camera is off. Thank you.",

    progressLabel: "Study steps",
    step_welcome: "Welcome",
    step_consent: "Consent",
    step_about: "About you",
    step_setup: "Setup",
    step_calibration: "Calibration",
    step_task: "Study",
    step_done: "Done",
    welcomeEyebrow: "An academic study of dog emotions",
    chipTime: "About 20 minutes",
    chipPrivate: "Video never leaves your computer",
    aoiHint: "Click areas on the drawing or in the list",

    codeTitle: "Your personal code",
    codeBody: "Keep this code. To delete your data in the future, go to {url} and enter it. We have no other way to identify you.",
    copyCode: "Copy",
    copied: "Copied",
    withdrawLaterTitle: "Delete my data",
    withdrawLaterBody: "Enter the personal code you received at the end of the study. All data collected from you will be deleted.",
    deleteMyData: "Delete my data",
    codeUnknown: "Code not found. Check that you typed it correctly.",
    withdrawnByCodeBody: "Your data has been deleted. Thank you.",
  },
};

const STORAGE_KEY = "facewag.lang";
let current = "he";
const listeners = new Set();

function readStored() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function initLang(fromUrl) {
  const candidate = fromUrl || readStored() || "he";
  current = STRINGS[candidate] ? candidate : "he";
  applyDocument();
  return current;
}

export function getLang() {
  return current;
}

export function setLang(lang) {
  if (!STRINGS[lang] || lang === current) return;
  current = lang;
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    /* storage unavailable: language just won't be remembered */
  }
  applyDocument();
  listeners.forEach((fn) => fn(lang));
}

export function otherLang() {
  return current === "he" ? "en" : "he";
}

export function onLangChange(fn) {
  listeners.add(fn);
}

export function t(key, vars = {}) {
  const value = STRINGS[current][key] ?? STRINGS.he[key] ?? key;
  if (typeof value !== "string") return value;
  return value.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? String(vars[k]) : `{${k}}`));
}

function applyDocument() {
  document.documentElement.lang = current;
  document.documentElement.dir = STRINGS[current].dir;
  document.title = STRINGS[current].title;
}
