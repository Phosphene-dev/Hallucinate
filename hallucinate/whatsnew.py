"""What's new in this version, shown once after an update (not on a first start). A few lines a person reads
in ten seconds; the changelog has the rest. Each line is translated when it's shown (context "WhatsNew"): only the
newest version's lines are ever shown, so translators can leave the older ones. A line can be (feature, text):
it's left out while that feature (shell.FEATURES) is switched off."""
from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication

HIGHLIGHTS = {
    "2.13.1": [
        QT_TRANSLATE_NOOP("WhatsNew", "Hallucinate now runs on Qt 6.12.1. Nothing should look or sound different: if something does, please report it."),
    ],
    "2.13.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Balance and mono in Settings → Sound, for hearing that's better on one side, a single earbud, or speakers far apart."),
        QT_TRANSLATE_NOOP("WhatsNew", "The tag editor can fill in tags from file names, such as “01 - Artist - Title”, with a preview first and undo."),
        ("soundsLike", QT_TRANSLATE_NOOP("WhatsNew", "Put a playlist or the songs to come in a smooth order, each leading into the one that sounds most like it.")),
        QT_TRANSLATE_NOOP("WhatsNew", "With the equalizer or crossfeed on, a change of speed now plays at that speed, at the same pitch."),
    ],
    "2.12.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Copy a playlist to a USB drive or SD card, for the car or a portable player: its ⋯ menu → Copy to a drive or folder."),
        QT_TRANSLATE_NOOP("WhatsNew", "Measured loudness can be saved into the files themselves, so other players play them evenly too (Settings → Sound)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Playlists can be imported and exported as XSPF, the format VLC uses."),
    ],
    "2.11.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Long files, like audiobooks and mixes, pick up where you left off."),
        QT_TRANSLATE_NOOP("WhatsNew", "Loop a part of a song: press B at its start and again at its end (or use the playback menu)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Leave a folder out of the library: choose it in Settings → Library, or put a file named .nomedia in it."),
    ],
    "2.10.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Big libraries load faster, and the seek bar works from the keyboard: Tab to it, then the arrow keys, Page Up/Down, Home and End."),
        QT_TRANSLATE_NOOP("WhatsNew", "Screen readers hear a name for every control, checked on every page."),
    ],
    "2.9.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "A wake-up alarm: a playlist starts at the time you choose, fading in from silence (Settings → Playback)."),
        QT_TRANSLATE_NOOP("WhatsNew", "A playlist can go to ListenBrainz as a private playlist there (its ⋯ menu)."),
        QT_TRANSLATE_NOOP("WhatsNew", "With crossfade on, the fade ends where a song's sound does, not after the silence some songs end with."),
    ],
    "2.8.0": [
        ("discover", QT_TRANSLATE_NOOP("WhatsNew", "Discover can show ListenBrainz's weekly playlists for you: the songs you have play from here, and the others are listed to look into (Settings → Discover).")),
    ],
    "2.7.0": [
        ("liked", QT_TRANSLATE_NOOP("WhatsNew", "Liking a song loves it on ListenBrainz too, free, and Settings → Scrobbling & sharing can like the songs you've loved there.")),
        QT_TRANSLATE_NOOP("WhatsNew", "Similar artists on an artist's page come from ListenBrainz, with no Last.fm key or Pro needed (Settings → Online & privacy)."),
    ],
    "2.6.2": [
        QT_TRANSLATE_NOOP("WhatsNew", "Fixes: casting to a Chromecast closes its connection cleanly, and the web remote takes a pairing code with letters such as é as just a wrong code."),
    ],
    "2.6.1": [
        QT_TRANSLATE_NOOP("WhatsNew", "Last.fm scrobbling still works with the key you have. Since 1 December, Last.fm needs Last.fm Pro for new keys, loves and its lookups."),
        QT_TRANSLATE_NOOP("WhatsNew", "Without Pro, similar artists, genres and bios come from the free sources, and your likes stay here. ListenBrainz needs no subscription."),
    ],
    "2.6.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Merge duplicates: Library health shows which copy stays, and it gets the others' likes, plays and playlist places."),
        QT_TRANSLATE_NOOP("WhatsNew", "Tidy up (Library health): fill in missing tags, merge duplicates and organize your files, step by step."),
    ],
    "2.5.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Organize files from their tags: an album's right-click → Organize files…, with every move shown first and an undo."),
        QT_TRANSLATE_NOOP("WhatsNew", "Hallucinate speaks German and Portuguese: Settings → Appearance → Language."),
    ],
    "2.4.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Stop after this song: the player bar's ⋯ menu, or press E."),
        QT_TRANSLATE_NOOP("WhatsNew", "Long lists have an A–Z rail to jump to a letter, and middle-click scrolls them as you move the mouse."),
        QT_TRANSLATE_NOOP("WhatsNew", "Albums, Artists, Songs and Genres open where you left them, even after a restart."),
    ],
    "2.3.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Home is yours to arrange: choose its sections and their order (a section's ⋯ menu, or Settings → Features → Home)."),
        QT_TRANSLATE_NOOP("WhatsNew", "New on Home: Jump back in, Today's mixes, Your playlists, Most played lately, Continue listening and Your stations."),
        QT_TRANSLATE_NOOP("WhatsNew", "Like what's playing with the heart beside the song, or press H. Daily mixes show their songs before you play them."),
        QT_TRANSLATE_NOOP("WhatsNew", "Library health fixes missing years, track numbers and artist or album tags all at once, after you check them."),
    ],
    "2.2.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Play on several AirPlay speakers and Snapcast rooms together, in step: cast button → Play on several together."),
        QT_TRANSLATE_NOOP("WhatsNew", "Your other computers' libraries can join this one (Settings → Remote & web on the one sharing, then Music servers here)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Hallucinate speaks Spanish: Settings → Appearance → Language → Español."),
    ],
    "2.1.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Play on AirPlay speakers and Snapcast rooms: they're in the cast button beside the volume."),
        QT_TRANSLATE_NOOP("WhatsNew", "Concerts near you by the artists you play, on Discover (Settings → Discover; off until chosen)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Artists like yours can show their pictures from Deezer, whichever source suggests them."),
    ],
    "2.0.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Discover: daily mixes, forgotten favourites, deep cuts and what you played on this day, all from your own library."),
        QT_TRANSLATE_NOOP("WhatsNew", "Right-click a song → Sounds like this, for songs that sound like it (tempo, key, energy), measured on your computer."),
        QT_TRANSLATE_NOOP("WhatsNew", "If you like: new releases and artists like yours with previews, and a wishlist (Settings → Discover; off until chosen)."),
    ],
    "1.13.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Bit-perfect playback (Settings → Sound): every song reaches your sound output untouched, at its own rate."),
        QT_TRANSLATE_NOOP("WhatsNew", "DSD files play, AutoEQ headphone profiles are applied exactly, and casting is gapless."),
        QT_TRANSLATE_NOOP("WhatsNew", "Hallucinate's sound goes to cast devices as 24-bit FLAC where they play it."),
    ],
    "1.12.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Your phone can play the music itself: in the phone remote, Play on → This phone."),
        QT_TRANSLATE_NOOP("WhatsNew", "Hand what's playing over to another computer running Hallucinate, and it carries on from the same place."),
        QT_TRANSLATE_NOOP("WhatsNew", "Both are in the cast button beside the volume; computers pair once with a code."),
    ],
    "1.11.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Play on a Chromecast, a Google or Nest speaker, or a DLNA/UPnP TV or speaker: the cast button beside the volume."),
        QT_TRANSLATE_NOOP("WhatsNew", "Send the original files, untouched, or Hallucinate's sound with your equalizer and ReplayGain (Settings → Casting)."),
        QT_TRANSLATE_NOOP("WhatsNew", "The window opens at the size you left it, maximized if it was."),
    ],
    "1.10.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Hallucinate speaks French now: pick a language in Settings → Appearance, or let it follow your system."),
        QT_TRANSLATE_NOOP("WhatsNew", "The web remote follows your phone's language, and Qt's own dialogs follow the app's."),
        QT_TRANSLATE_NOOP("WhatsNew", "Want it in your language? docs/translating.md shows how, no programming needed."),
    ],
    "1.9.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Everything working in the background shows at the foot of the sidebar, with Stop for each."),
        QT_TRANSLATE_NOOP("WhatsNew", "Settings search shows just the settings that match, and the Afterimage terminal can search, tune in and scan."),
        QT_TRANSLATE_NOOP("WhatsNew", "The web remote's queue: drag songs by their handle, swipe one away. And the Flatpak runs on ARM now."),
    ],
    "1.8.1": [
        QT_TRANSLATE_NOOP("WhatsNew", "The Flatpak starts again after Flathub's runtime update, and runtime updates can't stop it any more."),
        QT_TRANSLATE_NOOP("WhatsNew", "Aurora, Halo, Waves and Neon rain draw on every graphics card, and Tunnel glows when the music is quiet."),
        QT_TRANSLATE_NOOP("WhatsNew", "The Afterimage terminal's help is laid out to read, and the cockpit's buttons sit in one line."),
    ],
    "1.8.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "The music pauses when your headphones go, instead of carrying on out of the speakers (Settings → Playback)."),
        QT_TRANSLATE_NOOP("WhatsNew", "The web remote has lyrics that follow the song, the equaliser, and what you listened to last."),
        QT_TRANSLATE_NOOP("WhatsNew", "Covers that showed blank or garbled are mended, and Library health → Repair covers makes them all again."),
    ],
    "1.7.1": [
        QT_TRANSLATE_NOOP("WhatsNew", "Radio stations say “Connecting…” while they connect, every time, and the web remote shows them as LIVE."),
        QT_TRANSLATE_NOOP("WhatsNew", "A device you disconnect from the web remote leaves the list in Settings straight away."),
    ],
    "1.7.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Afterimage, a neon-noir theme (loud, quiet or alert): pick it in Settings → Appearance, then open Now Playing for a cockpit, or a terminal you can type commands into."),
        QT_TRANSLATE_NOOP("WhatsNew", "Covers in the player bar and mini player can spin like a record while you listen (Settings → Appearance)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Covers that showed blank or with a garbled band are mended, and the sidebar collapses smoothly."),
    ],
    "1.6.3": [
        QT_TRANSLATE_NOOP("WhatsNew", "The web remote has your internet radio and podcasts, and a Settings page (light or dark, and more)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Pick any accent colour you like: the + beside the swatches in Settings → Appearance."),
        QT_TRANSLATE_NOOP("WhatsNew", "Ctrl+K results can be clicked again, and genre pages scroll smoothly."),
    ],
    "1.6.2": [
        QT_TRANSLATE_NOOP("WhatsNew", "The mouse wheel moves Home's album shelves, covers no longer lose their top on hover, and every song list shows its album covers."),
    ],
    "1.6.1": [
        QT_TRANSLATE_NOOP("WhatsNew", "Home's album shelves move with the mouse wheel and by dragging again, and long song titles scroll in the player bar and mini player while they play."),
        QT_TRANSLATE_NOOP("WhatsNew", "The selection bar and Now Playing fit small windows."),
    ],
    "1.6.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Select anything, from anywhere: Ctrl+click, Shift+click, Ctrl+A or drag across a list, and gather songs, albums and artists from different pages. Drag a selection onto a playlist or the queue."),
        QT_TRANSLATE_NOOP("WhatsNew", "Add to playlist shows which playlists already have the song (and takes it out again), and the sidebar's playlists can be sorted."),
        QT_TRANSLATE_NOOP("WhatsNew", "Shift+wheel moves Home's album shelves, a dock or taskbar right-click has the player controls, and big numbers read 12,345."),
    ],
    "1.5.1": [
        QT_TRANSLATE_NOOP("WhatsNew", "Hallucinate now comes as a .deb for Debian and Ubuntu, an .rpm for Fedora and openSUSE, and a Nix flake, besides the AppImage and Flatpak."),
    ],
    "1.5.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "A Genres page in the sidebar: every genre in your tags (a song with several counts for each), and all the songs of the one you pick."),
        QT_TRANSLATE_NOOP("WhatsNew", "A spectrum analyzer: \"Spectrum analyzer…\" in a song's menu shows its spectrogram, as Spek does, and saves it to Pictures/Hallucinate."),
        QT_TRANSLATE_NOOP("WhatsNew", "Add to playlist works again from song and album menus, and from the player's ⋯ menu too."),
    ],
    "1.4.1": [
        QT_TRANSLATE_NOOP("WhatsNew", "Choose when a song is scrobbled to Last.fm or counted on ListenBrainz (Settings → Scrobbling & sharing), and whether they show it as playing now while it plays."),
        QT_TRANSLATE_NOOP("WhatsNew", "The AppImage shows its icon in docks and taskbars, also when AppImageLauncher or Gear Lever added it."),
    ],
    "1.4.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "The mouse wheel scrolls evenly, high-resolution wheels too (Settings → Appearance → Scroll speed)."),
        QT_TRANSLATE_NOOP("WhatsNew", "The tray icon works in the Flatpak, with a Go to menu of your pages and the media controls."),
        QT_TRANSLATE_NOOP("WhatsNew", "More choices: crossfade that leaves albums gapless, a fade on pause, volume step and maximum, the page it opens on, notifications only while you're elsewhere, and window buttons on the left."),
    ],
    "1.3.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Songs can show an E when they're explicit and a Hi-Res badge when they're 24-bit or more (Settings → Appearance, where you can also show every song's bit depth)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Scroll over the volume icon to change the volume, middle-click to mute; Now Playing has one too."),
        QT_TRANSLATE_NOOP("WhatsNew", "On Linux the window has its own title bar, built in (Settings → Desktop switches back). Closing the window asks again, and can keep the music playing in the background."),
    ],
    "1.2.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Two retro themes, Hi-Fi Deck and Beige Box, restyle the whole app like 90s hardware. They open Now Playing as the Deck: a hi-fi front panel with a cassette, a glowing display, an analyser and VU meters (the cassette button there switches to it in any theme)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Run Hallucinate without a window on a home server (hallucinate --headless), and control it from the command line (hallucinate cmd) or a terminal player (hallucinate tui)."),
    ],
    "1.1.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Control Hallucinate from your phone or another computer's browser: Settings → Remote & web. It's off until you switch it on, and only devices you pair with a one-time code can use it."),
        QT_TRANSLATE_NOOP("WhatsNew", "A security pass: every download is now in one signed checksum list, and notifications show song titles as plain text."),
    ],
    "1.0.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "Composers: Artists → Composers, and a page for each with their works and movements in order. Tempo and key from the tags too, to sort by and use in smart playlists."),
        QT_TRANSLATE_NOOP("WhatsNew", "Playlist folders in the sidebar (right-click a playlist → Move to folder)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Music server songs can be kept on this computer, to play without the server, offline mode included."),
        QT_TRANSLATE_NOOP("WhatsNew", "Search forgives typos, finds songs by genre and composer, and artist pages can show similar artists from Last.fm. Your library reads its files once more, for the new tags."),
    ],
    "0.9.9.9": [
        QT_TRANSLATE_NOOP("WhatsNew", "Settings is calmer: rarely needed options sit in subsections you can open, and Internet is now Online & privacy and Scrobbling & sharing. There's a text size choice too."),
        QT_TRANSLATE_NOOP("WhatsNew", "Mute with the volume icon or M; the queue shows the time left and can clear what's coming up."),
        QT_TRANSLATE_NOOP("WhatsNew", "Song rows link to their artist and album, artist and genre pages have a ⋯ menu, and Ctrl+K finds genres."),
        QT_TRANSLATE_NOOP("WhatsNew", "Lots of fixes: moved files keep their plays and likes, scrobbles never get stuck, Play next works with shuffle, and the equalizer can't distort."),
    ],
    "0.9.9.8": [
        QT_TRANSLATE_NOOP("WhatsNew", "Every genre has a page with its albums, artists and songs. Click a genre on an album, an artist, Now Playing or a song's menu to open it."),
        QT_TRANSLATE_NOOP("WhatsNew", "Albums → Genres shows every genre, and Songs can be sorted by genre (or artist, album or year)."),
    ],
    "0.9.9.7": [
        QT_TRANSLATE_NOOP("WhatsNew", "Albums can have several genres, the main one first. Filters and smart playlists match any of them, and Settings → Library chooses whether pages show all of them or just the main one."),
        QT_TRANSLATE_NOOP("WhatsNew", "Genres can also come from Discogs (with a personal token) and Last.fm, next to MusicBrainz. Genres you set yourself are never replaced."),
        QT_TRANSLATE_NOOP("WhatsNew", "Artist pages can show a bio from Wikipedia, Last.fm or Discogs (switch on looking them up in Settings → Internet & sharing), or one you write yourself."),
        QT_TRANSLATE_NOOP("WhatsNew", "Pages stay a readable width on ultrawide screens."),
    ],
    "0.9.9.6": [
        QT_TRANSLATE_NOOP("WhatsNew", "Saving genres found online for many albums is much faster, shows how far it has got (with Stop), and no longer makes the library rescan over and over."),
        QT_TRANSLATE_NOOP("WhatsNew", "Tags that fit in the room a file keeps for them are written in place, so editing tags is quicker too."),
    ],
    "0.9.9.5": [
        QT_TRANSLATE_NOOP("WhatsNew", "Fixed: the window could stop responding while ReplayGain measured your music. Songs are now measured in a separate helper, so a file the decoder chokes on can't freeze the app."),
        QT_TRANSLATE_NOOP("WhatsNew", "The Aurora, Halo and Waves visualizers work on every graphics driver, and glow for dark covers too."),
        QT_TRANSLATE_NOOP("WhatsNew", "Narrow windows: nothing runs off the edge, the sidebar folds to icons when there's no room, and the player bar keeps its parts apart."),
        QT_TRANSLATE_NOOP("WhatsNew", "Shrimp Boat, a soft peach, as an accent colour."),
    ],
    "0.9.9.4": [
        QT_TRANSLATE_NOOP("WhatsNew", "Music servers: songs on your Jellyfin, Navidrome or other Subsonic server join your library (switch it on in Settings → Features, then add a server in Settings → Music servers)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Star ratings are saved in the songs' own tags, and a cover you add is saved as cover.jpg in the album's folder, so other players see them too."),
        QT_TRANSLATE_NOOP("WhatsNew", "What you choose stays chosen: a cover you picked, a rating you cleared and your own lyrics are no longer replaced."),
        QT_TRANSLATE_NOOP("WhatsNew", "Fixed: the window could stop responding while left open, with a radio station from last time. Slow networks, sleeping disks and locked keyrings can't freeze it any more."),
    ],
    "0.9.9.3": [
        QT_TRANSLATE_NOOP("WhatsNew", "Rearrange the sidebar: drag an entry, right-click it, or use Settings → Features."),
        QT_TRANSLATE_NOOP("WhatsNew", "Find genres online, for one album in Edit album or for every album without one in Library health. You check what's found before anything is saved."),
        QT_TRANSLATE_NOOP("WhatsNew", "Internet radio lists the songs you heard, and radio and podcasts show how much you've listened."),
        QT_TRANSLATE_NOOP("WhatsNew", "Podcast episodes can count on Last.fm and ListenBrainz if you want (Settings → Internet & sharing)."),
        QT_TRANSLATE_NOOP("WhatsNew", "A full review for bugs and safety: safer links, downloads, updates and saving, and many small fixes."),
    ],
    "0.9.9.2": [
        QT_TRANSLATE_NOOP("WhatsNew", "Undo on the toasts after removing songs, clearing the queue, removing a station or marking a show played."),
        QT_TRANSLATE_NOOP("WhatsNew", "Click the playing song's cover or title to go to its album, station or show."),
        QT_TRANSLATE_NOOP("WhatsNew", "Song and episode lists work from the keyboard: arrows, Page Up/Down, Home, End, Enter and the Menu key."),
        QT_TRANSLATE_NOOP("WhatsNew", "Podcasts get their own settings: skip lengths, how often feeds are checked, what's kept, Up next across shows, show settings (speed, skip intro and outro, oldest first) and new-episode notifications."),
        QT_TRANSLATE_NOOP("WhatsNew", "Your own accent colour, themes that follow the system's light or dark mode, making your own theme, and the new Ribbon theme."),
        QT_TRANSLATE_NOOP("WhatsNew", "Two new visualizer styles, Halo and Waves, and a Reduce motion setting."),
        QT_TRANSLATE_NOOP("WhatsNew", "Back up and restore your likes, ratings, playlists, history, stations and podcasts (Settings → Library)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Search covers stations and podcasts too, and pages remember where you'd scrolled to."),
        QT_TRANSLATE_NOOP("WhatsNew", "An equalizer for each output device, Liked Songs in step with Last.fm loves, MusicBrainz lookup in the album tag editor, and ReplayGain measured for new music by itself (each is optional)."),
    ],
}


def highlights(version, feature_on=None):
    out = []
    for line in HIGHLIGHTS.get(version, []):
        feature, line = line if isinstance(line, tuple) else ("", line)
        if not feature or feature_on is None or feature_on(feature):
            out.append(QCoreApplication.translate("WhatsNew", line))
    return out
