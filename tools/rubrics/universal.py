"""ContentPilot universal video rubrics. Every styled video (every style, every shape) is
checked against ALL of these plus its own style rubrics (tools/rubrics/styles/<slug>.json).
ONE failed rubric = NON-VIABLE: the video is never shown or sent.
Format: (id, group, rule, how it is checked, auto-check name or None, shapes)
auto=None means a VISUAL rubric: Claude must look at real frames and answer pass/fail WITH evidence."""
ALL = ("9:16", "4:3", "16:9")
U = [
# ---- INPUT (what we start from) ----
("U01","Input","Source video opens and has a picture stream","ffprobe reads it","src_opens",ALL),
("U02","Input","Source is at least 3 seconds long","ffprobe duration >= 3 s","src_length",ALL),
("U03","Input","Source has audible speech, or the buyer chose a silent edit","mean volume above -45 dB on the source","src_audio",ALL),
("U04","Input","Every brand name, tool name and unusual word is confirmed by the buyer before it appears in any graphic","answers file lists confirmed words; none unconfirmed in titles, cards, big words, thumbnails","words_confirmed",ALL),
("U05","Input","Language set (English by default, or the language in brand.md) before transcribing","transcript language equals the set language","lang_set",ALL),
("U06","Input","Colours chosen (brand, style's own, or typed) and saved before the storyboard","answers file has colours","colours_set",ALL),
# ---- CUT AND SPEECH ----
("U07","Cut","The first word starts a sentence, not mid-sentence","first transcript word starts at a sentence start","visual",ALL),
("U08","Cut","The last word is complete and the video does not end mid-sentence","last words read as a finished sentence","visual",ALL),
("U09","Cut","No run of 4 or more words appears twice in the final transcript","re-transcribe the OUTPUT and compare","no_repeats",ALL),
("U10","Cut","No filler words (um, uh, er) left in the final transcript","re-transcribe the OUTPUT","no_fillers",ALL),
("U11","Cut","Every join sounds natural: crossfade of 150 ms or less, no click or pop","peak jump check at cut points","visual",ALL),
("U12","Cut","Length is sane: not shorter than 40% of the cleaned source and never over the platform limit unless the buyer chose it","ffprobe duration vs plan","duration_sane",ALL),
# ---- AUDIO ----
("U13","Audio","Sound runs from the first frame to the last","mean volume per second above -50 dB","audio_present",ALL),
("U14","Audio","Audio length equals picture length within 0.1 s","ffprobe stream durations","av_match",ALL),
("U15","Audio","Loudness between -19 and -13 LUFS (target -16)","ffmpeg ebur128","loudness",ALL),
("U16","Audio","True peak at or below -1.0 dBTP, no clipping","ffmpeg ebur128","true_peak",ALL),
("U17","Audio","No silent gap longer than 1.5 s inside the video","ffmpeg silencedetect at -40 dB","no_long_silence",ALL),
("U18","Audio","Music (if chosen) sits at least 14 dB under the voice and fades, never cuts off","measured voice vs music level, fade at the end","visual",ALL),
# ---- VIDEO FILE ----
("U19","File","Exact shape: 1080x1920 (9:16), 1440x1080 (4:3) or 1920x1080 (16:9), or the same shape at the source's lower resolution","ffprobe width x height","resolution",ALL),
("U20","File","Frame rate equals the source frame rate, constant","ffprobe r_frame_rate vs avg_frame_rate","fps",ALL),
("U21","File","H.264 video, yuv420p, AAC audio (plays on every phone)","ffprobe codec names","codec",ALL),
("U22","File","The file starts playing before it is fully downloaded (moov atom at the front)","atom scan","faststart",ALL),
("U23","File","No black frames anywhere","ffmpeg blackdetect","no_black",ALL),
("U24","File","No frozen picture longer than 2 s (a talking head always moves)","ffmpeg freezedetect","no_freeze",ALL),
("U25","File","File size under 500 MB, and a small 720p copy exists if the file is over 30 MB","stat","file_size",ALL),
("U26","File","Plain file name: <style>-<shape>.mp4, lower case, no spaces","regex","filename",ALL),
# ---- THE PERSON ----
("U27","Person","A face is found in at least 95% of sampled frames (every 0.5 s)","YuNet on each sampled frame","face_found",ALL),
("U28","Person","Top of the hair is never cropped: at least 2% of the frame height above it","YuNet face box","head_not_cropped",ALL),
("U29","Person","9:16: face height at least 12% of the frame and at least 90% of her face size in the source","YuNet","face_size_tall",("9:16",)),
("U30","Person","4:3 and 16:9: face height at least 18% of the frame height (she is never a small figure)","YuNet","face_size_wide",("4:3","16:9")),
("U31","Person","4:3 and 16:9: top of her head within the top 20% of the frame (she fills at least 80% of the height); tile styles within 22%","YuNet","head_top_wide",("4:3","16:9")),
("U32","Person","9:16: face centre between 15% and 85% of the width and head top no lower than 55% of the height","YuNet","tall_not_corner",("9:16",)),
("U33","Person","Never stretched or squashed: face width/height ratio within 6% of the source","YuNet median ratio vs source","aspect_kept",ALL),
("U34","Person","Face stays sharp: sharpness at least 60% of the source (not buried in blur or overlays)","variance of Laplacian on the face crop","face_sharp",ALL),
("U35","Person","No pop-up, card, caption or big word in front of her face, head, mouth, chin or neck in any sampled frame","visual_qa V3 on every sampled frame","vqa:V3",ALL),
("U36","Person","With nothing on screen in 4:3 and 16:9 she is centred; with a graphic she sits in a clean column with equal margins","visual check on 3 frames","visual",("4:3","16:9")),
# ---- CAPTIONS ----
("U37","Captions","Each caption shows 2 to 4 spoken words, one line","visual_qa V2","vqa:V2w",ALL),
("U38","Captions","Caption box never wider than 50% of the frame in 4:3 and 16:9, 80% in 9:16, and never a bar","visual_qa V2","vqa:V2",ALL),
("U39","Captions","Box hugs the words (padding at most the larger of 48 px or 1.2 x text height each side)","visual_qa V2","vqa:V2s",ALL),
("U40","Captions","Caption text contrast at least 7:1 measured from the real pixels","visual_qa V1","vqa:V1c",ALL),
("U41","Captions","Caption text at least 3.5% of the frame height","visual_qa V1","vqa:V1t",ALL),
("U42","Captions","Caption sits at least 40 px (4:3, 16:9) or 70 px (9:16) below the chin and never on the mouth","visual_qa V3 + chin measurement","vqa:V3",ALL),
("U43","Captions","Every word of every caption is visible (highlighted word included)","visual check on every caption frame","visual",ALL),
("U44","Captions","Caption words equal the words spoken at that moment (at least 95% match, within 0.3 s)","transcript compare","caption_words",ALL),
("U45","Captions","9:16 captions stay out of the platform zones: top 250 px, bottom 300 px, right 160 px","visual_qa safe area","vqa:V5",("9:16",)),
("U46","Captions","Caption disappears when a pop-up already shows the same words; no two graphics show the same words","visual check","visual",ALL),
# ---- GRAPHICS ----
("U47","Graphics","Every card, bubble, label and title text has contrast of at least 4.5:1","visual_qa V1","vqa:V1",ALL),
("U48","Graphics","Card text at least 2.2% and label text at least 1.8% of the frame height","visual_qa V1","vqa:V1t",ALL),
("U49","Graphics","No empty box, no stray dot, dash, circle, bar or line that is not in the style card","visual_qa V5","vqa:V5",ALL),
("U50","Graphics","Every element sits fully inside a 4% safe margin: nothing clipped by an edge","visual_qa V5","vqa:V5",ALL),
("U51","Graphics","Graphics land on the word they illustrate (within 300 ms)","timing compare with transcript","graphic_timing",ALL),
("U52","Graphics","About one graphic every 3 to 5 seconds, each about what is said at that moment","count per 10 s","graphic_rate",ALL),
("U53","Graphics","Only the buyer's real numbers: no invented stats, likes, counts or names","visual check against transcript","visual",ALL),
("U54","Graphics","Words that were not confirmed never appear in a title, card, big word, label or thumbnail","visual_qa V8","vqa:V8",ALL),
("U55","Graphics","Titles and cards are short phrases she actually says, never cut mid-phrase, never invented","visual check against transcript","visual",ALL),
("U56","Graphics","Pop-ups behind her are drawn with her cutout on top; nothing in front of her face","person mask composite","vqa:V3",ALL),
# ---- LAYOUT AND LOOK ----
("U57","Layout","No more than 40% of a 6x6 grid is plain empty background","visual_qa V6","vqa:V6",ALL),
("U58","Layout","Bars that belong at the bottom (tickers, lower bars) sit at the very bottom edge, under the caption","visual check","visual",ALL),
("U59","Layout","Same caption box colour and text colour in all three shapes","compare across shapes","visual",ALL),
("U60","Layout","Looks like the style's preview image (background, layout, pop-up kind); the blue silhouette is never copied or resized","side-by-side with previews/","visual",ALL),
("U61","Layout","Polish: soft real shadows, layered glows, one type scale, even radii and spacing, fonts from tools/fonts/ only","visual check","visual",ALL),
("U62","Layout","Style name shown on every storyboard still","visual","visual",ALL),
# ---- CUTOUT (styles that change the background) ----
("U63","Cutout","No old wall in hair gaps, no halo, no missing shoulder or neck, no lost eye whites, checked at 200% on white, black and the style colour","visual on a contact sheet","visual",ALL),
("U64","Cutout","No flicker: person mask changes smoothly between frames","mask overlap between frames","mask_flicker",ALL),
# ---- STORYBOARD AND DELIVERY ----
("U65","Match","The render matches the approved storyboard: captions, pop-ups and person within 2% of the frame height","compare layout files","storyboard_match",ALL),
("U66","Match","A storyboard page of stills was shown and approved BEFORE this render, and it has not changed since","answers file has approval","approved",ALL),
("U67","Delivery","The result message says the real duration and size, the Download tap, and the small copy when the file is over 30 MB","message check","visual",ALL),
("U68","Delivery","No tool words, file paths, error text, scores or rubric ids shown to the buyer","message check","visual",ALL),
("U69","Delivery","Ends with exactly one 'Next:' line naming the next command","message check","visual",ALL),
("U71","Person","Cutouts leave NO REMAINS of the old background: no see-through hole showing old wall (braid to neck, under the chin, arm to body), no old-wall rim or halo on the edge, no floating specks","remains_report on every sampled frame","cutout_holes",ALL),
("U72","Person","The WHOLE person is kept in a cutout: head, hair, shoulders and arms are there, not just a floating face","mask area and reach below the chin on every sampled frame","body_present",ALL),
("U70","Delivery","Measured values written down for this shape: person height, face height, caption width, contrast","scorecard","scorecard_numbers",ALL),
]
