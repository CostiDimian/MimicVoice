"use strict";
// Every word on the page, in English and Romanian.
const STRINGS = {
  en: {
    themeSwitch: "Switch between light and dark", uiLanguage: "Interface language", createSpeech: "Create speech", voice: "Voice",
    textLabel: "Text to speak", textPlaceholder: "Write what the voice should say", language: "Language", speed: "Speed", quality: "Quality",
    fast: "Fast", best: "Best", takes: "Takes", speak: "Speak", voices: "Voices", soundHere: "The sound appears here", working: "Working…", cancel: "Cancel", cancelling: "Cancelling", close: "Close",
    clips: "Clips", search: "Search clips", noMatch: "No clip matches your search.", emptyClips: "Your clips appear here after you press Speak.",
    emptyNoVoice: "Add a voice first, then write something for it to say.",
    player: "Player", play: "Play", pause: "Pause", position: "Position", closePlayer: "Close player", clip: "Clip",
    insertPause: "Add a pause", pauseMark: "[pause 0.5]", pronunciations: "Pronunciations",
    spelling: "Spelling", typosFound: "Possible typos: {n}. Press Shift+F10 on a word for corrections.", looking: "Looking for corrections…", noCorrection: "No corrections found", ignoreWord: "Ignore this word",
    suggestion: "With Romanian letters:", use: "Use", ignore: "Ignore",
    st_starting: "Starting", st_loading: "Loading the voice model", st_ready: "Ready", st_onDevice: "on {device}", st_sleeping: "Resting, memory is free",
    st_error: "Something is wrong", st_off: "Not running", freeHint: "Click to free the memory. The model loads again when you press Speak.",
    freed: "Memory freed. The model loads again when you need it.",
    gettingReady: "Getting ready", queued: "Waiting its turn", loading: "Loading the voice model", preparing_voice: "Preparing the voice",
    speaking: "Speaking", transcribing: "Writing the words", downloading: "Downloading", takeOf: "take {take} of {takes}",
    secondsLeft: "about {n} s left", minutesLeft: "about {n} min left", done: "Done",
    justNow: "just now", minAgo: "{n} min ago", hAgo: "{n} h ago", seconds: "{n} s",
    addVoice: "Add a voice", editVoice: "Edit “{name}”", editLabel: "Edit {name}", deleteLabel: "Delete {name}",
    deleteVoiceTitle: "Delete “{name}”?", deleteVoiceText: "The voice and its sample are removed from this computer. Clips you made with it stay.",
    deleteClipTitle: "Delete this clip?", keep: "Keep", del: "Delete",
    addIntro: "Record or choose clear speech without music or noise. You then pick the best 5 to 10 seconds.",
    editIntro: "If you change the words or the sample, the voice is prepared again. The old version stays until the new one works.",
    currentSample: "Current sample", replaceSample: "To replace it, record or choose a new one:",
    record: "Record", stopRecording: "Stop recording", sampleHint: "Record, or drop an audio file here", another: "Record again, or choose another file", chooseFile: "Choose file",
    reading: "Reading the audio…", selStart: "Start of selection", selEnd: "End of selection", scroll: "Move through the recording",
    selected: "Selected {sel} of {total}", playSelection: "Play selection", stop: "Stop",
    w_noise: "There is background noise. A quieter room gives a better voice.",
    w_pauses: "There is a pause longer than 1 second. Try a part without it.",
    w_quiet: "The sound is very quiet. Speak closer to the microphone.",
    w_clipping: "The sound is distorted in places (too loud). Record a little further from the microphone.",
    words: "Exact words in the sample", writeWords: "Write the words for me", checkWords: "Check the words and correct any mistakes.",
    downloadTitle: "Download the transcriber?", downloadText: "About 1.6 GB is downloaded once. Your audio stays on this computer.", download: "Download", notNow: "Not now",
    voiceName: "Voice name", voiceLanguage: "Language of the sample", notSet: "Not set",
    permission: "This is my voice, or I have this person’s permission", save: "Save", add: "Add voice",
    needSample: "Record or choose a sample first.", needWords: "Type the exact words spoken in the sample.", needName: "Give the voice a name.",
    needPermission: "Confirm that you may use this voice.", tooShort: "This recording is {n} s long. At least 3 s are needed.",
    tooLong: "This recording is longer than 10 minutes. Choose a shorter one.", micBlocked: "The microphone is not available. Allow it in the browser, or choose a file.",
    preparingNamed: "Preparing the voice “{name}”", voiceReady: "The voice “{name}” is ready.",
    takesCount: "{n} takes", takeN: "Take {n}", keepThis: "Keep this one", keepTitle: "Keep take {n}?", keepText: "The other takes are deleted.",
    keepOnly: "Keep it", goBack: "Go back",
    more: "More actions", dlWav: "Download WAV", dlOgg: "WhatsApp audio (OGG)", editSentences: "Edit sentences",
    sentencesTitle: "Edit sentences", sentencesIntro: "Play a sentence, change it if you like, then press Redo. The other sentences stay as they are.",
    sentenceN: "Sentence {n}", playSentence: "Play sentence {n}", redo: "Redo", redoDone: "The sentence was redone.",
    pronIntro: "When a word is said wrongly, write how it should sound. Your text stays as you wrote it.",
    word: "Word", say: "Say it like", addRow: "Add a word", removeRow: "Remove", pronSaved: "Pronunciations saved.", pronHalf: "Fill in both boxes, or remove the row.",
    err_offline: "MimicVoice is not running. Start it again, then reload this page.",
    err_local_only: "Only available on this computer.", err_too_large: "This file is too large.", err_no_text: "Type a text first.",
    err_voice_gone: "This voice no longer exists.", err_clip_gone: "This clip no longer exists.", err_busy: "Too many clips are waiting. Let some finish first.",
    err_voice_in_use: "This voice is in use. Wait for its clips to finish.", err_engine_busy: "Wait for the current clip to finish.",
    err_name_words_missing: "Fill in the name and the exact words.", err_bad_name: "Choose another name.", err_name_taken: "A voice with this name already exists.",
    err_no_permission: "Only add your own voice or one you have permission to use.", err_unreadable_audio: "This file could not be read as audio.",
    err_sample_length: "The sample is {seconds} s long. Use 3 to 20 s; 5 to 10 s is best.", err_sample_silent: "The sample is silent. Check your microphone.",
    err_unknown_job: "This task is no longer known. Reload the page.", err_out_of_memory: "Not enough memory. Close other programs or use a shorter text.",
    err_engine_stopped: "The voice engine stopped. Try again.", err_no_sound: "The model returned no sound. Try again or use a longer text.",
    err_model_missing: "The voice model is missing. Run the installer again.", err_not_redoable: "The sentences of this clip cannot be redone.",
    err_bad_pronunciation: "Check the pronunciations: up to 60 characters in each box, and each word only once.",
    err_transcriber_missing: "The transcriber is not downloaded yet.", err_download_failed: "The download failed. Check your internet connection and try again.",
    err_failed: "Something went wrong: {detail}", err_invalid: "Something in the form is not valid.",
  },
  ro: {
    themeSwitch: "Schimbă între luminos și întunecat", uiLanguage: "Limba interfeței", createSpeech: "Creează vorbire", voice: "Voce",
    textLabel: "Textul de rostit", textPlaceholder: "Scrie ce să spună vocea", language: "Limba", speed: "Viteza", quality: "Calitate",
    fast: "Rapidă", best: "Maximă", takes: "Variante", speak: "Rostește", voices: "Voci", soundHere: "Sunetul apare aici", working: "Lucrez…", cancel: "Anulează", cancelling: "Se anulează", close: "Închide",
    clips: "Clipuri", search: "Caută în clipuri", noMatch: "Niciun clip nu se potrivește cu ce ai căutat.", emptyClips: "Clipurile tale apar aici după ce apeși Rostește.",
    emptyNoVoice: "Adaugă mai întâi o voce, apoi scrie ce să spună.",
    player: "Redare", play: "Redă", pause: "Pauză", position: "Poziție", closePlayer: "Închide redarea", clip: "Clip",
    insertPause: "Adaugă o pauză", pauseMark: "[pauză 0,5]", pronunciations: "Pronunții",
    spelling: "Ortografie", typosFound: "Posibile greșeli: {n}. Apasă Shift+F10 pe un cuvânt pentru corecturi.", looking: "Caut corecturi…", noCorrection: "Nu am găsit corecturi", ignoreWord: "Ignoră cuvântul",
    suggestion: "Cu diacritice:", use: "Folosește", ignore: "Ignoră",
    st_starting: "Pornește", st_loading: "Se încarcă modelul vocal", st_ready: "Gata", st_onDevice: "pe {device}", st_sleeping: "În repaus, memorie liberă",
    st_error: "Ceva nu merge", st_off: "Oprit", freeHint: "Apasă ca să eliberezi memoria. Modelul se încarcă din nou când apeși Rostește.",
    freed: "Memoria a fost eliberată. Modelul se încarcă din nou când ai nevoie.",
    gettingReady: "Se pregătește", queued: "Își așteaptă rândul", loading: "Se încarcă modelul vocal", preparing_voice: "Se pregătește vocea",
    speaking: "Se rostește", transcribing: "Se scriu cuvintele", downloading: "Se descarcă", takeOf: "varianta {take} din {takes}",
    secondsLeft: "încă vreo {n} s", minutesLeft: "încă vreo {n} min", done: "Gata",
    justNow: "chiar acum", minAgo: "acum {n} min", hAgo: "acum {n} h", seconds: "{n} s",
    addVoice: "Adaugă o voce", editVoice: "Editează „{name}”", editLabel: "Editează {name}", deleteLabel: "Șterge {name}",
    deleteVoiceTitle: "Ștergi „{name}”?", deleteVoiceText: "Vocea și mostra ei sunt șterse de pe acest calculator. Clipurile făcute cu ea rămân.",
    deleteClipTitle: "Ștergi acest clip?", keep: "Păstrează", del: "Șterge",
    addIntro: "Înregistrează sau alege o vorbire clară, fără muzică sau zgomot. Apoi alegi cele mai bune 5–10 secunde.",
    editIntro: "Dacă schimbi cuvintele sau mostra, vocea se pregătește din nou. Versiunea veche rămâne până când cea nouă funcționează.",
    currentSample: "Mostra actuală", replaceSample: "Ca să o înlocuiești, înregistrează sau alege alta:",
    record: "Înregistrează", stopRecording: "Oprește înregistrarea", sampleHint: "Înregistrează sau trage aici un fișier audio", another: "Înregistrează din nou sau alege alt fișier", chooseFile: "Alege fișier",
    reading: "Se citește sunetul…", selStart: "Începutul selecției", selEnd: "Sfârșitul selecției", scroll: "Deplasează-te prin înregistrare",
    selected: "Selectat: {sel} din {total}", playSelection: "Redă selecția", stop: "Oprește",
    w_noise: "Se aude zgomot de fundal. Într-o cameră mai liniștită vocea iese mai bine.",
    w_pauses: "Există o pauză mai lungă de o secundă. Încearcă o porțiune fără ea.",
    w_quiet: "Sunetul este foarte încet. Vorbește mai aproape de microfon.",
    w_clipping: "Sunetul este distorsionat pe alocuri (prea tare). Înregistrează puțin mai departe de microfon.",
    words: "Cuvintele exacte din mostră", writeWords: "Scrie automat", checkWords: "Verifică textul și corectează eventualele greșeli.",
    downloadTitle: "Descarci modulul de transcriere?", downloadText: "Se descarcă o singură dată, aproximativ 1,6 GB. Sunetul tău rămâne pe acest calculator.", download: "Descarcă", notNow: "Nu acum",
    voiceName: "Numele vocii", voiceLanguage: "Limba mostrei", notSet: "Nespecificată",
    permission: "Este vocea mea sau am permisiunea acestei persoane", save: "Salvează", add: "Adaugă vocea",
    needSample: "Înregistrează sau alege mai întâi o mostră.", needWords: "Scrie cuvintele exacte rostite în mostră.", needName: "Dă un nume vocii.",
    needPermission: "Confirmă că ai voie să folosești această voce.", tooShort: "Înregistrarea are {n} s. Este nevoie de cel puțin 3 s.",
    tooLong: "Înregistrarea depășește 10 minute. Alege una mai scurtă.", micBlocked: "Microfonul nu este disponibil. Permite-l în browser sau alege un fișier.",
    preparingNamed: "Se pregătește vocea „{name}”", voiceReady: "Vocea „{name}” este gata.",
    takesCount: "{n} variante", takeN: "Varianta {n}", keepThis: "Păstreaz-o pe asta", keepTitle: "Păstrezi varianta {n}?", keepText: "Celelalte variante sunt șterse.",
    keepOnly: "Păstrează", goBack: "Înapoi",
    more: "Mai multe acțiuni", dlWav: "Descarcă WAV", dlOgg: "Audio pentru WhatsApp (OGG)", editSentences: "Editează propozițiile",
    sentencesTitle: "Editează propozițiile", sentencesIntro: "Ascultă o propoziție, schimb-o dacă vrei, apoi apasă Refă. Celelalte rămân cum sunt.",
    sentenceN: "Propoziția {n}", playSentence: "Redă propoziția {n}", redo: "Refă", redoDone: "Propoziția a fost refăcută.",
    pronIntro: "Când un cuvânt este spus greșit, scrie cum ar trebui să sune. Textul tău rămâne cum l-ai scris.",
    word: "Cuvântul", say: "Se pronunță", addRow: "Adaugă un cuvânt", removeRow: "Elimină", pronSaved: "Pronunțiile au fost salvate.", pronHalf: "Completează ambele căsuțe sau elimină rândul.",
    err_offline: "MimicVoice nu rulează. Pornește-l din nou, apoi reîncarcă pagina.",
    err_local_only: "Disponibil doar pe acest calculator.", err_too_large: "Fișierul este prea mare.", err_no_text: "Scrie mai întâi un text.",
    err_voice_gone: "Această voce nu mai există.", err_clip_gone: "Acest clip nu mai există.", err_busy: "Prea multe clipuri în așteptare. Lasă câteva să se termine.",
    err_voice_in_use: "Vocea este folosită acum. Așteaptă să se termine clipurile ei.", err_engine_busy: "Așteaptă să se termine clipul în lucru.",
    err_name_words_missing: "Completează numele și cuvintele exacte.", err_bad_name: "Alege alt nume.", err_name_taken: "Există deja o voce cu acest nume.",
    err_no_permission: "Adaugă doar vocea ta sau una pentru care ai permisiune.", err_unreadable_audio: "Fișierul nu a putut fi citit ca audio.",
    err_sample_length: "Mostra are {seconds} s. Folosește între 3 și 20 s; ideal 5–10 s.", err_sample_silent: "Mostra nu are sunet. Verifică microfonul.",
    err_unknown_job: "Această sarcină nu mai este cunoscută. Reîncarcă pagina.", err_out_of_memory: "Memorie insuficientă. Închide alte programe sau folosește un text mai scurt.",
    err_engine_stopped: "Motorul vocal s-a oprit. Încearcă din nou.", err_no_sound: "Modelul nu a produs sunet. Încearcă din nou sau scrie un text mai lung.",
    err_model_missing: "Modelul vocal lipsește. Rulează din nou instalarea.", err_not_redoable: "Propozițiile acestui clip nu pot fi refăcute.",
    err_bad_pronunciation: "Verifică pronunțiile: cel mult 60 de caractere în fiecare căsuță și fiecare cuvânt o singură dată.",
    err_transcriber_missing: "Modulul de transcriere nu este încă descărcat.", err_download_failed: "Descărcarea a eșuat. Verifică internetul și încearcă din nou.",
    err_failed: "Ceva nu a mers: {detail}", err_invalid: "Ceva din formular nu este valid.",
  },
};
let ui = localStorage.getItem("mv-ui") ?? (navigator.language.toLowerCase().startsWith("ro") ? "ro" : "en");
if (!STRINGS[ui]) ui = "en";
const locale = () => ui === "ro" ? "ro-RO" : "en-GB";
const num = (n, digits = 1) => Number(n).toLocaleString(locale(), { minimumFractionDigits: digits, maximumFractionDigits: digits });
function t(key, params = {}) {
  return (STRINGS[ui][key] ?? STRINGS.en[key] ?? key).replace(/\{(\w+)\}/g, (m, k) => params[k] ?? m);
}
// Server errors are {code, text, ...params}.
function errText(error) {
  if (typeof error === "string") return error;
  if (error?.code && STRINGS.en["err_" + error.code]) {
    const params = { ...error };
    if (typeof params.seconds === "number") params.seconds = num(params.seconds);
    return t("err_" + error.code, params);
  }
  return error?.text ?? t("err_invalid");
}
// Marks in the HTML: data-i18n (text), data-i18n-ph (placeholder), data-i18n-label (aria-label).
function translatePage() {
  document.documentElement.lang = ui;
  for (const e of document.querySelectorAll("[data-i18n]")) e.textContent = t(e.dataset.i18n);
  for (const e of document.querySelectorAll("[data-i18n-ph]")) e.placeholder = t(e.dataset.i18nPh);
  for (const e of document.querySelectorAll("[data-i18n-label]")) e.setAttribute("aria-label", t(e.dataset.i18nLabel));
}
