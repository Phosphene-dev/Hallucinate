# Manual QA checklist

## Release testing for 2.0.0

- [ ] Discover with a library you've listened to for a while: daily mixes appear (titles make sense for your
      music, mostly songs you know plus a few you don't), the same all day, different tomorrow; play, shuffle,
      queue and "Save as a playlist" from a mix's menu.
- [ ] Each shelf's ⋯ → Hide this shelf: it goes (Undo brings it back), Settings → Discover shows it off; turning
      it on there brings it back. Features → Discover off: the page leaves the sidebar, Ctrl+K and the tray.
- [ ] Right-click an album, song or artist in Discover → Not interested: it goes (Undo), Settings → Discover lists
      it, Let back in returns it. Not interested is not offered anywhere outside Discover.
- [ ] Home: Rediscover and On this day are gone unless turned on in Features → Home.
- [ ] A new library (no listening yet): Discover says there's nothing to suggest yet, calmly.
- [ ] Sounds like this: with nothing playing, the background list shows "Listening to your music: x of y" after
      a short while; play something and it stops within a moment, stop playing and it carries on ~15 s later.
      The computer stays responsive (it runs at low priority). On a laptop on battery it waits (Settings can allow it).
- [ ] Right-click a song → Sounds like this → Play it and songs like it: the song plays first, then songs that
      really do sound alike (try a quiet acoustic song and a loud electronic one). Add to the queue and Save as a
      playlist work; a song not listened to yet is listened to first ("Listening to the song first…").
- [ ] Settings → Discover → Sounds like this: each choice changes the next pick (flow vs most alike, how many,
      tempo, keys, own artist, per artist); Pause/Resume/Listen now; Forget what it has heard asks first, then
      starts again. Features → Sounds like this off: the menu entry goes and nothing is measured.
- [ ] Radio mode with "Radio mode picks songs: By how they sound" and "Both ways": the songs that follow make sense.
- [ ] Windows: the helper runs below normal priority (Task Manager → Details) while listening in the background.
- [ ] Discover with a fresh profile: the "Look beyond your library?" card shows once at the bottom; Not now hides it
      for good. Nothing is sent anywhere until New releases or Artists like yours is turned on (watch the network).
- [ ] New releases on: within a minute or so (the background list shows "Looking for new releases"), releases from
      artists you play appear with covers; ones you own don't; Settings choices (kinds, live, compilations, window)
      change the shelf; right-click → Add to wishlist, Look for it…, Open on MusicBrainz, Not interested.
- [ ] Artists like yours with each source (ListenBrainz, Deezer, Last.fm): sensible artists, "Like X, Y"; ▶ plays a
      preview from Deezer and from Apple, the music pauses and carries on after; pressing again stops it.
- [ ] Offline mode on: the shelves keep what was found, say offline mode is on, and nothing is asked (no previews).
- [ ] Wishlist: add, note, Look for it at each store, Remove (Undo). Add an album that's on it to your library and
      rescan: it's ticked off with a toast.

## Release testing for 1.13.0

- [ ] Headphone correction: choose a headphone with a ParametricEQ profile; the Equalizer lists its filters; switch
      one off and on (heard, and the drawn curve follows); no clipping on loud masters.
- [ ] Bit-perfect playback on Linux with PipeWire: switch it on in Settings → Sound; play a 44.1 kHz and then a
      96 kHz song: `pw-metadata -n settings 0` shows clock.force-rate following them and the signal path says
      Bit-perfect; the volume slider stays at 100% (moving it says to use the system's volume). Switch it off (and
      separately, quit while it's on): clock.force-rate goes back to 0 and the EQ, ReplayGain and volume return.
- [ ] DSD: play a .dsf and a .dff album (DSD64, and DSD128 if you have one) at each of the three rates in Settings →
      Sound: clean sound, gapless between tracks, seeking works; the signal path shows DSD64 → the chosen rate;
      with bit-perfect on, PipeWire follows the chosen rate (not 352.8 kHz).
- [ ] Gapless casting: play a gapless album (a live album, or a classical one) on a Chromecast and on a DLNA
      renderer: no gap or pause between songs, and the app follows each new song; reorder the queue mid-song and
      the device plays the new next one; a renderer without gapless support still moves on (after a second or two).
- [ ] Casting with Hallucinate's sound: the device plays the FLAC stream (Chromecast, a DLNA TV that lists FLAC);
      a DLNA device that doesn't list it gets WAV and plays it.
- [ ] Bit-perfect on Windows with a USB DAC: Settings → Sound shows "Take the output by itself (exclusive mode)";
      play a 44.1 kHz then a 96 kHz 24-bit song: the DAC's display (or its control panel) follows, the signal
      path says Bit-perfect, and a YouTube video in a browser is silent meanwhile; pause for 10 s: the browser's
      sound comes back; play again: Hallucinate takes the DAC again. With exclusive mode disallowed in the
      device's Properties → Advanced, music still plays and the signal path says why it isn't bit-perfect.
- [ ] Bit-perfect on macOS: Audio MIDI Setup shows the output's format following each song (44.1 → 96 kHz);
      switching bit-perfect off, or quitting, puts back the rate it had.
- [ ] Bit-perfect elsewhere (Flatpak, PulseAudio): it still plays; the signal path says the output may convert
      the rate.

## Release testing for 1.12.0

- [ ] The phone as the player (Android Chrome, and an iPhone): Play on → This phone plays the song there, from where
      it was; the computer goes quiet. Pause, seek, next and volume from the computer and from the phone's remote
      work; a song ending moves to the next; the lock screen shows the song and its buttons work.
- [ ] With the phone's screen locked for a few songs: does it carry on to the next song? (iPhones may hold the page;
      note what happens.)
- [ ] This computer (on the phone or the desktop menu) brings the music back at the phone's place; closing the
      remote's page on the phone does too.
- [ ] Handoff, with two computers (Remote & web on, network allowed, on both): each shows the other under Hand
      over to another computer; pair with the code; hand over a playing album: it carries on there from the same
      place and this one pauses. A song only this computer has plays there too, streamed from here.
- [ ] Handoff with a typed address (on a network that blocks broadcasts), a wrong code (says so), Forget in
      Settings → Remote & web (needs pairing again), and with the firewall on (firewalld: the remote's port).

## Release testing for 2.13.1

- [ ] The AppImage on a Linux without libva (a minimal install, or `ldconfig -p | grep libva` shows nothing):
      it starts and plays. The Windows build and the Flatpak play as before; Copy debug info (Settings) says
      Qt 6.12.1.

## Release testing for 2.13.0

- [ ] Settings → Sound → Balance to the left on headphones: the right side goes quieter, Even brings it back.
      Mono with a hard-panned old stereo record: both ears hear everything. Bit-perfect on: both step aside.
- [ ] Equalizer (or balance) on, speed 1.5×: it plays faster at the same pitch, and the seek bar keeps up with
      the sound over a whole song. A podcast at 2× sounds clear.
- [ ] Badly tagged files named "01 - Artist - Title": select them → Edit tags → Fill in from the file names…:
      the preview shows each change; Save, then check another player sees the tags; Undo the last one.
- [ ] A queue mixing quiet and loud songs → Smooth order: similar songs come together; Undo puts it back. A
      playlist's ⋯ → Put in a smooth order, then Undo on the notice.

## Release testing for 2.12.0

- [ ] A playlist's ⋯ → Copy to a drive or folder → a USB stick: Artist/Album folders and an .m3u8 appear, and the
      stick plays in a car or another player. Again: only new songs are copied. Stop part-way from the sidebar.
      A folder inside your music folders is refused.
- [ ] Settings → Sound → Save measured loudness into the files… after measuring an album: the confirmation says
      how many; another player (foobar2000, Strawberry) shows the gain. The files still play and keep their tags.
- [ ] Export a playlist as XSPF, open it in VLC; import a VLC .xspf.

## Release testing for 2.11.0

- [ ] A file over 20 minutes: play it a few minutes in, play something else, come back: it picks up there and
      says so; Start over goes to the beginning. Quit and reopen: still picked up. Settings → Playback switch off.
- [ ] B at one place, B a little later: the seek bar shades the loop and it repeats; B again stops it. A loop
      to the end of a song never runs on into the next one. The playback menu does the same.
- [ ] Folders → right-click a folder inside a music folder → Leave this folder out: its songs go, and Settings →
      Library lists it; Let back in brings them back with their likes. A .nomedia file in a folder does the same.
- [ ] The alarm a minute from now with the computer suspended until well after: on waking, a notice says it was
      missed.

## Release testing for 2.10.0

- [ ] A big library (tens of thousands of songs): the window opens at once and stays responsive while the
      library loads; search answers as you type.
- [ ] Tab to the seek bar (a focus ring shows): arrows, Page Up/Down, Home and End move through the song.
      On a radio station Tab passes it by.
- [ ] With Orca (Linux) or NVDA/Narrator (Windows): Settings → Casting's firewall commands and the ListenBrainz
      token and Last.fm secret fields are read out with what they are.

## Release testing for 2.9.0

- [ ] Settings → Playback → Wake-up alarm on, two minutes from now, today ticked, a playlist chosen, fade 30
      seconds: at that minute it plays from silence up to your volume (the volume slider doesn't move), with a
      "Good morning" toast. Try it now does the same at once; pausing during the fade leaves the volume as it was.
- [ ] With music already playing at the alarm's time: it's left alone. Computer asleep through the alarm, woken
      ten minutes later: it stays quiet. A deleted playlist: the toast says there was nothing to play.
- [ ] Connected to listenbrainz.org: a playlist's ⋯ → Send to ListenBrainz: a toast while sending, then how many
      went and how many weren't found, with Open showing the private playlist there. Liked Songs and a smart
      playlist too. Not connected, or a server of your own: no such item. Offline: says so.
- [ ] Crossfade 6 s, a song that ends with ten seconds or more of silence: the next song fades in as its sound
      ends, not after the silence. The switch beside crossfade off: it fades after the silence, as before.

## Release testing for 2.8.0

- [ ] Settings → Discover → ListenBrainz's weekly playlists on, connected to listenbrainz.org: Discover shows
      "Made for you by ListenBrainz" with Weekly Jams (and Weekly Exploration, Daily Jams if ListenBrainz made
      them), each saying how many of its songs you have. The play button plays those; Show its songs lists them,
      then the others under "Not in your library", each with the heart for the wishlist; Open on ListenBrainz opens
      the playlist there.
- [ ] Restart: the shelf shows at once, without asking ListenBrainz again (the log); Check now asks again.
- [ ] Not connected: Settings says to connect ListenBrainz first and the shelf doesn't show. A server of your own
      (Maloja…): no shelf. Offline mode: what's kept still shows, nothing is asked.
- [ ] Python 3.10 or 3.11 from source with PySide6 6.12.1: runs and quits cleanly.

## Release testing for 2.7.0

- [ ] Connected to listenbrainz.org before the update: once, a toast says liking a song now loves it on
      ListenBrainz, with Turn off (which unticks the switch in Settings → Scrobbling & sharing). Not again after a
      restart. With Liked songs switched off (Settings → Features): no toast, and What's new doesn't mention it.
- [ ] Like a well-known song: it shows as loved on your ListenBrainz profile within a few seconds; unlike it: the
      love goes. An obscure or misspelled song is just left out (a line in the log).
- [ ] Like the songs I've loved on ListenBrainz: a toast says how many were liked here.
- [ ] With a server of your own (Maloja…): neither the switch nor the button shows, and nothing is sent.
- [ ] Settings → Online & privacy → similar artists on, with no Last.fm key: an artist page shows similar artists
      "From ListenBrainz", the links opening ListenBrainz.

## Release testing for 2.6.1

- [ ] With an existing Last.fm key and no Pro: songs still scrobble and show as playing now. Liking a song with
      loves sync on: the status says loves need Pro, the like stays, scrobbling goes on. Like the songs I've loved:
      says it needs Pro. Import history from Last.fm: says it needs Pro (not "couldn't reach Last.fm"). An artist's
      similar artists and Discover's artists like yours still come (from the free sources).
- [ ] With a key Last.fm turns down (a made-up one): said once in Settings with Try again; scrobbles wait (also
      after a restart); no retry every few minutes in the log. A good key: Try again sends what waited.
- [ ] Settings → Scrobbling & sharing: ListenBrainz first, then Last.fm with what needs Pro. The welcome's
      scrobbling step says a new key needs Pro.

## Release testing for 2.6.0

- [ ] Library health → Probable duplicates → Review and merge…: the best copy is marked; click another; untick a
      set. Merge with "Leave the library": the copy kept has the others' likes, plays and playlist places; the
      others are in Settings → Library's removed songs. With "Go to the trash": the files are in the system trash.
      A copy that's a CUE sheet's song stays in the library.
- [ ] Library health → Tidy up…: three steps (fill in tags, merge duplicates, organize) with what each found;
      each button does its step; a step with nothing left shows a tick.

## Release testing for 2.5.0

- [ ] An album's right-click → Organize files…: the moves are listed before anything moves (from → to), each inside
      its own music folder. Pick another pattern chip, then type one: the list follows; a pattern without {title}
      or with an unknown {part} says why. Move: the files are where it said, with their lyrics file and the
      folder's cover; old folders that emptied are gone; the album's likes, plays and ratings are still there and
      its songs are in their playlists. Undo the last organize: everything is back where it was.
- [ ] Library health → Organize files on a whole library (a copy of it!): skipped songs (CUE sheets, music
      servers) are counted, nothing lands on another file, Stop stops with the library right. During a scan, Move
      waits.
- [ ] Settings → Appearance → Language → Deutsch, then Português: every page, menu, dialog and toast reads
      naturally, nothing spills out of its card at a narrow window, counts read right (1 Titel / 2 Titel; 0 música,
      1 música, 2 músicas), dates are local (Montag, 3. März; segunda-feira, 3 de março). The Afterimage terminal
      replies in the language with its columns lined up; the commands typed stay English.
- [ ] The web remote on a phone set to German, then to Portuguese (Brazil): it opens in that language before and
      after pairing.

## Release testing for 2.4.0

- [ ] The player bar's ⋯ → Stop after this song: ticked; the song ends and nothing plays next. E toggles it and
      says so; Ctrl+K has it. The sleep timer's End of current track is the same tick.
- [ ] Middle-click in Songs (and Albums, an album, Settings): the anchor appears; the mouse below scrolls down,
      above scrolls up, faster further away; a click, the wheel or Esc stops it. Middle-click on the volume icon
      still mutes. Settings → Appearance → untick it: a middle click does nothing.
- [ ] Scroll far down Songs, Albums, Artists and Genres; visit other pages and come back: each is where it was,
      on a big library too. Quit from one of them and start again: still there. Settings → Appearance → untick
      remembering: after a restart they start at the top.
- [ ] The A–Z rail: Songs (by title), Albums (A–Z), Artists (A–Z) and Genres (A–Z) on a big library: letters at
      the right; click and drag along them, the list follows and the letter shows large. Another sort: gone.
      Settings → Appearance → untick: gone everywhere. Nothing in a row is covered by it.
- [ ] Home: right-click a playlist card (Play, Shuffle, Open), an episode, a station; point at the random album,
      listening card and facts: a ⋯ in the corner opens the section's menu.
- [ ] Library health: Find all years, then Find all track numbers before reviewing the years: both cards offer
      Review, each with its own. Saving a few hundred albums' track numbers takes seconds, not a minute.

## Release testing for 2.3.0

- [ ] The covers in long lists (Songs, an album, Liked) during and after a scan, on a computer with a graphics card:
      every song shows its cover (or the ♪ when it has none), never a blank square, without scrolling away and back.
- [ ] Settings, Stats, Discover and History: open each, go elsewhere, come back: quick, and as you left them
      (Settings' search and scroll, History's filters). A new listen shows in History without leaving it.
- [ ] Discover → a daily mix: clicking shows its songs; Play, Shuffle, Add to queue and Save work from there, and
      double-clicking a song plays the mix from it. The card's play button plays at once. Settings → Discover →
      Clicking a mix → Plays it: a click plays again.
- [ ] The heart beside the playing song (player bar, mini player): one click likes, another unlikes, and Liked Songs
      follows; H does the same from any page and says which. No heart for a radio station or a podcast episode.
      Settings → Appearance → untick the heart: gone from both.
- [ ] Home: the usual sections in order (random album and listening side by side on a wide window, facts, Jump back
      in, Today's mixes, Recently added, Your playlists, Most played lately; Continue listening and Your stations
      when podcasts and radio are on and have something). A section's ⋯ menu and right-click: Move up/down, Hide
      (with Undo), Customize Home… opens Settings → Features → Home. There, tick/untick and reorder; Home follows at
      once and keeps it after a restart; Reset brings back the usual Home. A playlist card opens the playlist, its
      play button plays it; a mix card shows its songs; See all goes to the right page.
- [ ] Library health, with a few albums missing years or track numbers and songs without an artist or album (in
      Artist/Album folders, "Album (1997)" folders, "01 - Title" files): Find all / Guess all on each card shows
      what it found; change one, untick one, save. The files get only what was ticked (check in another tag
      editor), the counts drop, and a year or number you set yourself in the meantime isn't overwritten. Stop works
      part way. In offline mode it still reads the names, without asking MusicBrainz.

## Release testing for 2.2.0

- [ ] Two AirPlay speakers (or shairport-sync on two machines) → cast menu → Play on several together: both play in
      step (stand between them: no echo). Pause, seek, next: they stay together. The volume moves both.
- [ ] An AirPlay speaker with a Snapcast room: heard together, close enough not to notice in different rooms.
- [ ] Switch one speaker off while the group plays: a message says it dropped out, the other plays on.
- [ ] Quit while casting to one device, start again: "Play on … again?" appears once it's found; Play there works.
- [ ] Crossfade set to a few seconds: songs from different albums crossfade on an AirPlay speaker; an album plays
      gapless.
- [ ] `hallucinate cmd cast`, `cast Kitchen`, `cast here`; the terminal version's Play on view (c).
- [ ] Two computers: pair them (cast button → Hand over to another computer), switch on Paired computers can play
      my library on one; on the other, Settings → Music servers → Add …'s library. Its songs appear (albums,
      artists, covers) and play; switching sharing off makes them unavailable; Remove takes them away.
- [ ] Settings → Discover and Sounds like this: change every choice, leave Settings and come back, restart: each
      stays as chosen.
- [ ] Settings → Appearance → Language → Español (a Spanish speaker, ideally): every page reads naturally, nothing
      spills out of its button or line; counts read right (« 1 canción », « 2 canciones », « 0 canciones »),
      dates are Spanish (lunes, 3 de marzo de 2025). The phone remote on a phone set to Spanish opens in Spanish.

## Release testing for 2.1.0

- [ ] Snapcast (a snapserver with a snapclient or two, e.g. on a Raspberry Pi): the cast button lists each room
      within a few seconds (or, on a network without mDNS, once its address is typed in Settings → Casting →
      Snapcast servers). Picking a room plays the song there from the same place; the speakers stay in sync.
- [ ] On a Snapcast room: pause, seek, next and previous answer within about a second; an album plays without gaps;
      the volume slider moves the room's speakers (Snapcast's own app shows the same); the queue ends quietly.
- [ ] "Play here instead": the room goes back to the stream it played before, and Hallucinate's stream is gone
      from the server (Snapcast's app no longer lists it).
- [ ] An internet radio station or a music server's song while on a Snapcast room: skipped with a message.
- [ ] With the firewall on: the message names the port after the cast port, and the command in Settings → Casting
      (which now opens both) fixes it.
- [ ] An AirPlay speaker (an AirPort Express, a speaker or receiver with AirPlay, or shairport-sync on a
      Raspberry Pi): the cast button lists it within a few seconds; picking it plays the song there from the same
      place (after about two seconds). Pause, seek, next and previous answer straight away; an album plays without
      gaps; the volume slider moves the speaker's volume, and it's the same next time.
- [ ] Concerts near you: switch it on in Settings → Discover, type your town (it says what it found, or
      that it can't find it), set up a Ticketmaster key (a wrong one says so). Discover shows upcoming shows by
      artists you play, soonest first; Tickets opens the ticket page; Not interested hides that artist's shows;
      a bigger distance finds more. Offline mode: what was found stays, nothing is asked.
- [ ] An Apple TV or HomePod: plays, or (when it's set to need pairing or a password) says why it can't.
- [ ] Switch the AirPlay speaker off while playing: within about 20 seconds the music waits here, paused.
- [ ] Press play while "Getting ready for…" shows (Hallucinate's sound on a Chromecast or DLNA device), and pause
      while it shows: once ready the device plays or stays paused as last asked.

## Release testing for 1.11.0

Casting needs real devices: as many of these as you have.

- [ ] A Chromecast or Google/Nest speaker: the cast button lists it within a few seconds; picking it carries the
      playing song on there from the same place, and this computer goes quiet. Pause, seek, next, previous, the
      volume slider (the device's volume), media keys and the tray control it. A song finishing moves to the next.
- [ ] A DLNA/UPnP TV, receiver or speaker (or Kodi, or BubbleUPnP's renderer on a phone): the same.
- [ ] "Play here instead" (the menu, Ctrl+K or Settings → Casting) resumes here at the device's place; this
      computer's volume is as it was.
- [ ] Unplug the device or switch off its Wi-Fi while playing: the music waits here, paused, and a toast says so.
- [ ] Settings → Casting → Hallucinate's sound with the equalizer on: the difference is audible on the device, and
      the next song starts without a long wait. A WavPack or APE file and a CUE sheet album play in either setting.
- [ ] A music server's song and an internet radio station play on the device.
- [ ] With the firewall on (firewalld on Fedora/Bazzite): if nothing plays, the message names the port; the
      command in Settings → Casting fixes it.
- [ ] The phone remote: Play on lists the devices, casts and comes back, and says which device is playing.
- [ ] Settings → Features → Casting off: the button, menu item, Ctrl+K entries, settings section and the phone
      remote's button all go.
- [ ] The window (#153): resize it, quit, start again: same size; maximize, quit, start: maximized. On X11 and
      Windows it opens in the same place; a place on a monitor that's since been unplugged isn't used.

## Release testing for 1.10.0

- [ ] Settings → Appearance → Language: pick Français. Every page, the sidebar, menus, dialogs (OK/Annuler too), toasts
      and the tray menu change at once, without a restart; pick English, and back. "As the system" follows the desktop's
      language (start with `LANGUAGE=fr` or a French session).
- [ ] In French: counts read right (« 1 morceau », « 2 morceaux », « 0 morceau »), dates and hours are French (lundi
      3 mars, 15 h), Settings → Numbers still applies, and nothing is cut off or spills out of a card in a narrow window.
- [ ] The Afterimage terminal in French: replies and help are French, the commands typed stay English (`play`,
      `queue rm 2`, `help`).
- [ ] The web remote on a phone set to French opens in French, before and after pairing; its Settings → Language picks
      English or Français and remembers it.
- [ ] Windows and macOS builds: the web remote opens (it couldn't in 1.9), and French works.
- [ ] Untagged songs show « Artiste inconnu » / « Album inconnu » in French.
- [ ] Settings → Desktop → own title bar: the window's corners are rounded around the sidebar panel's (GNOME,
      KDE, a tiling compositor); maximized and full screen they're square; the switch beneath turns them off.

## Release testing for 1.9.0

- [ ] Start a library rescan and Library health → Measure loudness at once: the sidebar's foot shows both (a ring
      with "2" when collapsed); click it, Stop each.
- [ ] Settings → search "numbers": only the Numbers row, with a bar beside it; Enter scrolls to it; Ctrl+F from
      Settings focuses the search; "appearance" shows the whole section.
- [ ] `hallucinate --safe-mode`: the visualizer and moving effects are off, the message's button turns them back on.
- [ ] Afterimage terminal: `search <artist>`, then `play 2`, `queue 1`; `album <name>`; `tune`; `scan`.
- [ ] Web remote on a phone: drag a queue song by its handle; swipe one away, then Undo.
- [ ] Recap and the other pages: counts follow Settings → Appearance → Numbers.
- [ ] aarch64 (a Linux phone or ARM laptop): `flatpak install` from the .flatpakref; it starts and plays.

## Release testing for 1.8.1

- [ ] Now Playing → each visualizer (Aurora, Halo, Waves, Neon rain, Tunnel especially): none is blank, on any GPU.
- [ ] Afterimage terminal: `help` reads in columns under headings; `help queue` shows one part; narrow the window too.
- [ ] Afterimage cockpit: shuffle, previous, play, next, repeat and volume sit on one line.
- [ ] Flatpak: `flatpak update` (runtime and app), then it starts, plays, shows the tray icon and follows the theme.

## Release testing for 1.8.0

- [ ] Play through headphones, unplug them: the music pauses with a message. Settings → Playback → off: it carries on.
- [ ] Web remote → Now Playing → Lyrics button: the lyrics follow the song. EQ button: Off and each preset work.
- [ ] Web remote → Library → Recent: your last songs; tapping one plays it.
- [ ] Library health → Repair covers…: confirm, a rescan runs, covers come back whole. Damaged covers lists any left.
- [ ] Settings → About → Copy debug info: it has a "Covers:" line.
- [ ] Afterimage terminal: `history`, `top week`, `queue rm 1`, `queue mv 2 1`, `eq`, `eq off`, `out`, `lyrics`, `n`, `p`.
- [ ] Afterimage: the volume slider glows with a diamond thumb; the open page has a glowing bar in the sidebar.
- [ ] Covers: during and after a scan of new music, no blank or garbled covers; nothing needs a restart.

## Release testing for 1.7.1

- [ ] Play a song, then a radio station: "Connecting…" shows in the player bar until it plays. Then another station.
- [ ] Web remote, a station playing: time listened, a bar that can't be dragged, LIVE at the end. A song: as before.
- [ ] Settings → Remote & web open, then Web remote → Settings → Disconnect: the device leaves the list at once.

## Release testing for 1.7.0

- [ ] Settings → Appearance → Theme → Afterimage (then Quiet, then Alert): glowing edges, HUD corners, scanlines.
      Back to Hallucinate: none of it is left (no scanlines, corners or neon edges).
- [ ] Now Playing in Afterimage: Cockpit (cover in a turning ring, gauges, sync bar seeks when clicked), Terminal,
      Classic. A new song: a title card in the cockpit, a glitch over the window.
- [ ] Visualizer chips in Afterimage: Tunnel, Wires and Neon rain move with the music.
- [ ] Terminal: type `help`, `play <something in your library>`, `vol 40`, `seek 1:00`, `pin signal`, `stats`,
      `whoami`, `exit`. ↑ brings back the last command, Tab completes one.
- [ ] Settings → Appearance (in Afterimage): each option turns its effect on or off; Reset these options.
- [ ] Settings → Appearance → Covers in the player bar: a record that spins while playing, stops on pause.
      Web remote → Settings → Spinning record: the same there.
- [ ] Home during a scan: no blank or garbled covers. Collapse the sidebar: no icon jumps right and back.
- [ ] Settings → Remote & web with the queue open: a paired device's details wrap. Web remote → Disconnect:
      no cover behind the pairing form.

## Release testing for 1.6.3

- [ ] Ctrl+K: click a result (a page, an album, a song): it opens or plays.
- [ ] Web remote: Library → Radio plays a station; Library → Podcasts → a show → an episode plays, Next and Queue work.
- [ ] Web remote → Settings: Light/Dark/Automatic, Open on, Keep the screen on, Cover background, Disconnect.
- [ ] Web remote: the play button turns into pause while playing.
- [ ] Settings → Appearance → +: pick a colour; it shows live; Cancel goes back; Use keeps it.
- [ ] Settings → Library → Rescan now: the sidebar bar fills from the left.
- [ ] A genre with a couple of hundred songs scrolls smoothly.

## Release testing for 1.6.2

- [ ] Home: the mouse wheel over a shelf moves its albums (each "Wheel over a row of albums" choice).
- [ ] Home: a hovered cover lifts without losing its top.
- [ ] Songs page after a fresh scan: every song whose album has a cover shows it.
- [ ] With songs selected, resize the window back and forth: the bar changes layout without flickering.
- [ ] With songs selected, open Now Playing: the bar is hidden; close it: the bar and selection are back.

## Release testing for 1.6.1

- [ ] Home: drag a shelf sideways with the mouse; turn the wheel over a shelf (it moves); scroll down the page
      from above the shelves (the page keeps going).
- [ ] Point at an album on Home: its cover lifts without being cut off at the top.
- [ ] Select songs in a small and a large window: every action is in the bar or under More.
- [ ] Now Playing in a small window (and with lyrics): nothing runs off the window.
- [ ] A long song title scrolls in the player bar and mini player while playing, and stops when paused.
- [ ] Flatpak: Show in folder after saving a recap card and a spectrogram.

## Release testing for 1.6

- [ ] Ctrl+click songs on one artist page, then albums on another: the bar counts both, and Add to playlist
      adds every song.
- [ ] Drag down a song list with the mouse: the songs passed over are selected. Drag one of them onto a playlist
      in the sidebar: the selection is added. With a touchpad or touch screen the list still scrolls.
- [ ] Add a song to a playlist it's already in: it's left out (or asked about, per Settings → Library).
      The Add to playlist menu ticks that playlist; choosing it takes the song out.
- [ ] Sidebar playlists: each order in the sort button's menu; "My own order" with Move up/down.
- [ ] Home: Shift+wheel over a shelf moves it; the back/forward buttons appear on hover. Try the setting.
- [ ] Right-click Hallucinate in your dock or taskbar (KDE, GNOME's dash, Plank, Waybar's taskbar…): Play/Pause,
      Next, Previous, Mini Player and Quit work, and start it when it isn't running.
- [ ] Numbers in the thousands on Home and Stats are grouped; each choice in Settings → Appearance → Numbers.
- [ ] With PipeWire's allowed rates including 44100, a 44.1 kHz song's signal path says "Untouched" and that
      PipeWire switches the output.
- [ ] Remove a music folder and add it back (or import Last.fm history before the first scan): History and
      Recap show the songs as in the library once the scan ends.

## Release testing for 1.0

The checks people do by hand before 1.0: things that need real hardware, real accounts, real services or a
real desktop, which the automated suite can't reach. Tick what passes; for anything that doesn't, report:

- what you did, what you expected and what happened (a screenshot or a short clip helps)
- Settings → About → **Copy debug info** (version, OS, Qt, audio backend and device; no personal paths)
- if it crashed: the report the next start offers, copied in full
- for sound problems: the file's format (the badge or the signal path readout) and the output device

Run from a terminal (`hallucinate` or the AppImage) so any warnings it prints can be pasted too.

Already confirmed on Hyprland with 0.9.9.2: finding, adding and playing internet radio stations, and
finding, following and playing podcasts.

### 1. Everyday use (a week on your real library)
- [ ] Start-up time from launch to a usable window, first start and later starts (rough seconds is fine).
- [ ] Scan your whole library: how long, and do the counts on Home look right? Any songs missing or doubled?
- [ ] Leave it playing for hours: no stutters, no growing memory (check `htop` or a system monitor now and
  then and note the number), no rising CPU while paused or hidden.
- [ ] Gapless albums (a live album or a DJ mix, in FLAC and in MP3): no clicks, gaps or doubled audio at the
  joins.
- [ ] Crossfade on, then off: transitions sound right both ways.
- [ ] ReplayGain on (track, then album): loud and quiet albums come out about even.
- [ ] Settings → Playback → **Measure new music by itself after each scan**: add an album without ReplayGain tags, rescan,
  and check it gets measured (the signal path shows a gain) without slowing the app down.
- [ ] Anything that looks wrong at your window sizes, including tiled half and quarter screen: clipped text,
  overlapping buttons, things spilling out of cards.

### 2. Hyprland and the desktop
- [ ] Media keys and `playerctl play-pause / next / previous / position 30`, with the window focused and not.
- [ ] Desktop notifications on track change (Settings → Desktop) and for new podcast episodes.
- [ ] The tray icon (if your bar has a tray): click, middle-click, menu; "keep playing in the tray".
- [ ] The mini player (`Ctrl+M`): floats on top, with LIVE for a station and skip buttons for an episode.
- [ ] Mouse back and forward buttons step through pages; pages come back scrolled where you left them.
- [ ] Drag files and folders in from your file manager.
- [ ] Discord Rich Presence, if you use it: songs, stations and episodes all show sensibly.
- [ ] HiDPI or fractional scaling, if you use it: sharp covers and text, nothing clipped.

### 3. Sound hardware
- [ ] Switch output device during playback (speakers, headphones, a USB DAC or Bluetooth): audio moves
  without a restart. Unplug the chosen one: it falls back to the default; plug it back: it returns.
- [ ] Equalizer → **Separate settings for each output**: set a different curve on two devices,
  switch between them (and unplug/replug), and check each keeps its own.
- [ ] Headphone correction (search your model) and crossfeed: audible, and the signal path says so.
- [ ] Bluetooth headphones: play/pause buttons on the headset work.

### 4. Online accounts and services
- [ ] Last.fm: connect, scrobble a few songs, check they appear on your profile once each.
- [ ] Settings → Scrobbling & sharing → **Liking a song loves it on Last.fm**: like a song, check it's loved on Last.fm;
  unlike it, check the love goes. Then **Like the songs I've loved on Last.fm**: the toast's count looks right and those songs
  appear in Liked Songs.
- [ ] ListenBrainz: connect with a token and check listens arrive.
- [ ] Edit album → **Look up on MusicBrainz** on a few albums (one well-known, one obscure, one multi-disc,
  one with odd characters in its name): the right release is near the top, and saving fills in title, album
  artist, year, genre and (if ticked) track titles correctly. Check the files with another tagger if you can.
- [ ] Fetch a missing cover, and **Fetch all missing covers** from Library health.
- [ ] Lyrics: synced lyrics for a few well-known songs; nudge the timing and save.
- [ ] Turn on offline mode, then use the app normally for a while: nothing online should happen (no covers,
  no lyrics, no feeds), and scrobbles should go once it's off again.
- [ ] A feed or station link that's wrong or down: the message says why in plain words.

### 5. Podcasts beyond the basics
- [ ] Up next: line up episodes from two shows, reorder by "Put first", play through; each one leaves Up
  next when played.
- [ ] Show settings: oldest first, hide played, a speed of its own (change the speed while it plays and
  check the show keeps it), skip intro and outro.
- [ ] Settings → Podcasts: skip lengths (the buttons follow), what plays after an episode, how close to the
  end counts as played, and each "keep downloads" choice (until played, newest few, until removed).
- [ ] Downloads: download an episode, go offline, play it. Remove all downloads, check the space shown.
- [ ] Leave the app running past a refresh interval: new episodes appear, and a notification comes.
- [ ] OPML: export your shows, import them into another podcast app (and back).
- [ ] Internet radio: leave a station on for an hour (song titles keep updating; a dropped connection comes
  back by itself).

### 6. Your data
- [ ] Settings → Library → **Back up…**, then on another account, computer or a fresh config:
  **Restore…**. Likes, ratings, playlists, play counts, history, stations and podcasts with their progress all
  come back. Restore the same backup twice: nothing doubles.
- [ ] Import from another player you've used (Strawberry, Clementine, Rhythmbox, MusicBee, iTunes,
  foobar2000).
- [ ] Update from an older version (keep your config): the **What's new** card shows once and nothing is lost.
- [ ] AppImage: Settings → About → check for updates, then "Update now" when the next release is out.

### 7. Feature switches and settings
- [ ] Settings → Features: switch each one off and look for anything of it left anywhere (sidebar, Ctrl+K,
  search results, menus, Home, Settings, shortcuts, notifications). Switch it back: everything returns.
- [ ] Read through every Settings section as a new user would: anything confusing, badly worded, in the wrong
  section or hard to find with the settings search?

### 8. Looks
- [ ] Every theme (including Ribbon and the pride themes): text, hover, selection and disabled controls stay
  readable. Your own accent colour on a light and a dark theme.
- [ ] **Follow the system's light or dark mode**: flip it in your desktop settings (or `gsettings set
  org.gnome.desktop.interface color-scheme prefer-dark`) and the app follows.
- [ ] **Make my own theme…**: edit some colours, save, restart: it's still there and selectable.
- [ ] Every visualizer in Now Playing (F) and on the Visualizer page, especially Halo and Waves: smooth, in the
  cover's colours, nothing stuck after a song change.
- [ ] **Reduce motion**: nothing slides, zooms, spins or drifts.

### 9. Accessibility
- [ ] With Orca on: move through the sidebar, a song list, a podcast's episodes, Settings and a dialog; every
  control says what it is and does.
- [ ] The whole app from the keyboard alone: Tab through every page, arrows in lists, Enter to play, Menu key
  (or Shift+F10) for menus, Esc closes dialogs.

### 7a. New in 1.5
- [ ] Genres page: every genre in the tags, A–Z / most songs / most played, the filter; a tag with several
  genres ("Pop; Indie") shows its song under each; picking a genre lists all its songs, in each order; Play,
  Shuffle and "Albums & artists". A narrow window shows the list, then the songs with a back button.
- [ ] Spectrum analyzer from a song's ⋯ menu and the player's ⋯ menu: an MP3 shows its cut-off (16–19 kHz), a
  CD-quality FLAC reaches 22 kHz; Save image lands in Pictures/Hallucinate (the Flatpak too) and Show in folder
  opens it there.
- [ ] Add to playlist from a song's, an album's, a genre's and the player's menus adds the songs; the + on a song
  says it was queued.
- [ ] Show in folder (song menu, album menu, recap) opens the file manager with the file selected, Flatpak too.
- [ ] A first scan of a big folder: songs appear on Home, Albums, Artists and Songs while it runs.
- [ ] Artists → Composers opens at once in a big library (thousands of composers).

### 8a. New in 1.4, on every desktop
Run these on each desktop you have: KDE Plasma (Wayland and X11), GNOME (Wayland, with and without the
AppIndicator extension), Cinnamon, XFCE, MATE, COSMIC, and the tiling compositors (Hyprland, niri, Sway with
Waybar's tray). Note which desktop and session (`echo $XDG_CURRENT_DESKTOP $XDG_SESSION_TYPE`) with any failure.
- [ ] Tray icon, from the Flatpak too: it appears with the window open, stays while it's open, and turns up
  even if the bar's tray starts after Hallucinate. Click brings the window back; the menu's Go to opens each
  page; Play/Pause, Previous and Next work. GNOME without the AppIndicator extension: no icon, and closing to
  the background says how to get the window back.
- [ ] Title bar default on a fresh config: built in on GNOME Wayland, Hyprland, niri and Sway; the desktop's
  own frame on KDE, COSMIC and X11 desktops. Buttons on the left (Settings → Desktop) put close first.
- [ ] Mouse wheel: one notch moves the same distance on every page (Settings is the long one); quick notches
  add up; a high-resolution wheel (Logitech G502 X and similar) moves as far as a normal one; Scroll speed
  changes it. A touchpad still scrolls smoothly.
- [ ] Notifications: none while Hallucinate's window is in front, one per song while you're in another window
  (and every time with "Even while … in front").
- [ ] Crossfade on: an album plays gaplessly; shuffle across albums crossfades. Fade on pause and play; play
  pressed during the fade-out comes straight back.
- [ ] Volume step and maximum volume (Settings → Playback) apply to the wheel on every volume control and to
  the Up/Down keys.
- [ ] Open on: Home, a page, or "the page I left it on"; Start playing when Hallucinate opens.
- [ ] Library: switching off the start-up scan and the folder watcher; Rescan still finds new songs.
- [ ] Visualizer in the background: full, slower, paused (watch CPU in a system monitor).

### 9a. New in 1.3 (the first tester's report)
- [ ] Settings → Desktop → "Show desktop notifications when tracks change": the next song shows a notification
  with its album and cover (mako, dunst, swaync and GNOME/KDE alike); skipping through songs updates one
  notification instead of stacking them.
- [ ] "When I close the window: Ask every time": closing asks. "Keep playing in the background" hides the window
  and the music goes on; opening Hallucinate again (launcher, `hallucinate`) brings it back. On Hyprland
  without a tray in the bar, a notification says so the first time.
- [ ] New playlist (and Rename, Save queue as playlist): the name field fits inside the dialog.
- [ ] Lyrics in the side panel and in Now Playing keep clear of the edges; long lines wrap.
- [ ] The Visualizer page and an album, artist and podcast page: rounded corners, no square edge to the glow.
- [ ] A 24-bit FLAC shows Hi-Res; an iTunes/Qobuz download marked explicit shows E (song lists, the player bar,
  Now Playing, the web remote, `hallucinate cmd status`). Settings → Appearance switches each off, and can show
  every song's bit depth.
- [ ] Volume: scroll over the icon (5% a notch), middle-click mutes; Now Playing's volume icon opens a slider
  above it; in a narrow window the bar's icon does too. The mini player's icon scrolls and mutes.
- [ ] Linux: the window has the built-in title bar (no Qt frame on Hyprland). Drag the top row or the sidebar's
  name to move it (floating), double-click to maximize, resize by the edges, Minimize/Maximize/Close work and
  Close asks as above. Settings → Desktop: hide Minimize; switch back to the system title bar (no restart).
- [ ] The mini player follows the title bar setting (no Qt frame; drag it by its background).
- [ ] Retro themes: the window buttons, badges and volume slider fit Hi-Fi Deck and Beige Box.
- [ ] A server or LXC with PipeWire libraries but no PipeWire running: `hallucinate --headless` starts (it uses
  PulseAudio then; Copy debug info says which sound system it chose).

### 9b. New in 1.0
- [ ] Tag a few songs with a composer, work and movement (tag editor → More fields): Artists → Composers lists
  them; the composer's page shows the work with its movements in order. Play a work; Play all.
- [ ] Album page: Composer links. Song menu: Go to composer. Search and Ctrl+K: a composer's name.
- [ ] A FLAC with BPM and INITIALKEY: Songs → Sort by tempo shows "128 BPM · Am". A smart playlist "Tempo is
  more than 120" finds it; one "Key is Am" too.
- [ ] Search "radiohed" (or any name with a letter wrong): "Showing results for radiohead".
- [ ] Right-click a playlist → Move to folder → New folder…; the sidebar shows the folder, which opens and
  closes and is remembered. Rename the folder, then Ungroup it.
- [ ] With a music server: right-click an album → Keep on this computer; Settings → Music servers counts it.
  Switch offline mode on: the album still plays. Remove the copies.
- [ ] With Last.fm set up, switch on similar artists: an artist page lists them; Play a mix plays songs by them.
- [ ] Upgrading from 0.9.9.9: the library reads its files again once, and everything carries on working.

### 10. New in 1.0 (earlier in the cycle)
- [ ] Search a genre name (say "shoegaze"): songs with that genre are listed, songs named for it first.
- [ ] Songs → Most played and Recently added; Artists → the drop-down's four orders, kept after a restart.
- [ ] A genre page → ⋯ → Rename genre…: type a new name; the page shows it once the songs are retagged. Rename
  one to a genre you already have: the note says they join, and afterwards there's one page.
- [ ] A playlist → ⋯ → Make a copy; add a song twice → Remove repeats; the header shows its length.
- [ ] Queue → Shuffle (shuffle mode off): the songs to come are mixed, the playing one stays; Undo.
- [ ] Sleep timer → End of this album: playback pauses when the next song is from another album.
- [ ] Songs → filter by a genre → Shuffle: only the shown songs play. Search → Play all.

### 10b. New in 0.9.9.9
- [ ] Settings: subsections start closed; open one, leave Settings and come back, it's still open. Search
  "preamp" or "discogs": the subsection holding it opens. Text size changes the whole app.
- [ ] Online & privacy → Offline mode while a radio station plays: it stops; a podcast download pauses and
  carries on when offline mode is switched off.
- [ ] Mute with the volume icon and with M; the volume comes back as it was.
- [ ] Queue: Delete on a song removes it (Undo brings it back); "Clear upcoming"; the header shows time left.
- [ ] Shuffle on, then Play next on a song: it plays next.
- [ ] Move an album's folder within your music folder and rescan: its likes, plays and ratings are kept.
- [ ] Song rows: click the artist or album; the artist and genre pages' ⋯ menus; Ctrl+K "genre name".
- [ ] Keyboard only: Tab to a song row (it highlights), Space plays it; arrows move on an artist page.

### 11. New in 0.9.9.8
- [ ] An album with several genres: click each genre under Genres; its page lists the albums, artists and songs
  carrying it, and "Goes with" lists genres found alongside. Play all and Shuffle play every song of it.
- [ ] The same from an artist page, from Now Playing (the view closes) and from a song's right-click menu.
- [ ] Albums → Genres: a tile per genre; Most songs and A–Z reorder them.
- [ ] Songs → Sort by genre: grouped by main genre, songs without one last; the order is kept after a restart.

### 12. New in 0.9.9.7
- [ ] Library health → Albums without a genre → **Find all online**: each album suggests up to three genres;
  click the genres found to add or remove them. Save: the album page shows them all, the first as the main one.
- [ ] Songs → filter by one of an album's later genres: its songs are listed. A smart playlist "Genre is" that
  genre finds them too.
- [ ] Settings → Library: switch off "Show every genre on album and artist pages": only the main genre shows.
  Switch on "Show every genre of the playing song": Now Playing lists them all.
- [ ] Settings → Online & privacy → paste a Discogs token → **Connect Discogs**: "Connected as <you>". Find a
  genre in the tag editor: the note says which sources it came from.
- [ ] A fresh start (move the config folder aside): the welcome's third step lists features and going-online
  choices; internet radio, podcasts, music servers and bio lookups start off; what you tick is on afterwards.
- [ ] Settings → Online & privacy → switch on "Look up an artist's bio". Open an artist: About shows a bio
  (from Wikipedia) with its source; click the source to open it. Pick
  another source for them; **Write your own**, Save; it stays after a restart. **Remove mine** brings the
  fetched one back. With "Look up an artist's bio" off, or offline mode on, nothing is looked up.
- [ ] On an ultrawide screen (or a maximised window wider than about 2200 pixels): Home, an artist, an album,
  Stats and Settings stay centred at a readable width.

### 13. New in 0.9.9.6
- [ ] Library health → Albums without a genre → **Find all online**, then save them all: "Saving genres to your
  files: n of m albums" counts up, the number of albums without a genre goes down as it goes, and the library
  doesn't keep rescanning. **Stop** part-way keeps the ones done.
- [ ] Edit a song's tags (a genre, a rating): it saves at once, and the song still plays.

### 14. New in 0.9.9.5
- [ ] Settings → **Measure songs without ReplayGain** (search "ReplayGain") on your whole library: the window keeps
  responding throughout, and it finishes (a few songs may count as failed). `htop` shows a second Hallucinate
  process while it measures, gone a minute after.
- [ ] Play a few songs: the waveform appears in the seek bar for each.
- [ ] Visualizer: every style draws, including Aurora, Halo and Waves, and also with a black or grey cover.
- [ ] Shrink the window to half the screen, and open the queue: the sidebar folds to icons, nothing in
  Settings runs off the right edge, and the player bar's title, badges, controls and time don't overlap.
- [ ] Settings → Appearance → the Shrimp Boat accent (peach).

### 15. New in 0.9.9.4
- [ ] **Leave it open overnight** with a radio station restored from last time, not playing: still responding
  in the morning. Then press play: the station connects and plays what's on now.
- [ ] Pause a station for a few minutes, then play: it reconnects without fuss.
- [ ] Music servers (Settings → Features → Music servers, then Settings → Music servers): add your Navidrome or
  Jellyfin server; its songs appear in Songs, Albums, Artists and search, and play, seek and skip like files.
  Stop the server: its songs are passed over, and come back within a few minutes of it returning. Remove it:
  its songs leave the library.
- [ ] Rate a song, then look in another player (or a tagger): the rating is in the file. Clear it, rescan:
  it stays cleared.
- [ ] Add a cover to an album: cover.jpg appears in its folder (and in the files, if "Also embed" is on).
- [ ] With your music on a USB or network drive that's gone to sleep: play a song from it, and switch songs
  while it wakes. The window keeps responding ("Opening…" shows while it waits).
- [ ] Lock your keyring (or log in without it unlocked) and start the app: it opens, and Last.fm says it's
  waiting for the keyring.

### 16. New in 0.9.9.3
- [ ] Sidebar: drag entries into a new order, right-click → Move up/down, Alt+Up/Down on a focused entry, and the
  list in Settings → Features (with Reset). The order survives a restart, and switching a page off and on keeps
  its place.
- [ ] Library health → Albums without a genre → **Find all online** on your real library (it takes a couple of
  seconds an album; **Stop** works part-way). In the review: are the genres right? Are the artist-based ones
  (unticked) sensible? Change one, pick an alternative for another, untick a few, Save, and check the files'
  tags in another tagger.
- [ ] **Find genre** on a single Library health row, and **Find online** next to Genre in Edit album and Edit
  tags (one song).
- [ ] Internet radio → **Heard on the radio**: after an hour on a station the songs are listed with the right
  times; search, Find in your library, Copy, Remove and Clear work.
- [ ] **Your listening** on the radio and Podcasts pages: the hours look about right for this week, month and
  all time.
- [ ] Last.fm/ListenBrainz with radio scrobbling on: songs heard on the radio scrobble with no album (not the
  station's name). With **Count podcast episodes** on, an episode scrobbles as the show and its title.
- [ ] CPU with the window focused and music playing, on your real GPU (`htop`): note the number; turn off
  **Animated background** in Settings → Appearance and note it again.

### 14. macOS (Apple Silicon)
The macOS app isn't signed, so the first start needs **right-click → Open** (or `xattr -dr
com.apple.quarantine /Applications/Hallucinate.app`). Then:
- [ ] It opens, scans `~/Music` or a chosen folder, and plays FLAC, MP3, AAC/ALAC, Opus and WAV.
- [ ] Seek, pause, next; gapless and crossfade sound right.
- [ ] Output device switching (built-in speakers, headphones, AirPods or a DAC).
- [ ] Covers, Now Playing (F) and the visualizers draw (they use Metal there), and themes look right.
- [ ] Menu-bar/tray icon, the mini player, drag and drop from Finder, Cmd-key shortcuts where expected.
- [ ] Last.fm sign-in through the browser, and that it's remembered (the macOS keychain).
- [ ] Known gap: the keyboard's media keys and Control Centre's Now Playing aren't connected on macOS yet.
  Say whether that matters to them.
- [ ] Note the macOS version and Mac model in the report.

## Detailed checks

Use representative files from a library you are permitted to test. Record the
OS, Qt/PySide6 version, FFmpeg backend version, audio device, sample filename,
and result for each run. For codec checks, verify both imported metadata and
actual audible playback in this app; successful scanning alone is not proof a
codec decodes.

## Formats, tags, and playback

- [ ] FLAC: tagged file, cover art, play, pause, seek forward/backward, next.
- [ ] MP3: ID3v2 tags/art, VBR file, playback and seeking.
- [ ] OGG/Vorbis: tags/art, playback and seeking.
- [ ] Opus: tags/art, playback and seeking.
- [ ] M4A/AAC: tags/art, playback and seeking.
- [ ] M4A/ALAC: lossless playback and seeking.
- [ ] WAV: RIFF INFO tags, ID3-tagged WAV, untagged filename fallback, seeking.
- [ ] APE: real APE audio file, APEv2 tags, playback and seeking. Automated tests
  currently exercise APE metadata using a synthetic header only, not a decoder.
- [ ] WMA: tags, playback and seeking.
- [ ] WavPack and AIFF: playback, seeking, and tag fallback.
- [ ] Missing tags, Unicode tags/paths, multi-disc/track numbers, and embedded art.
- [ ] Zero-byte, truncated, malformed-tag, and random-byte files: scans complete,
  invalid files are counted/ignored, and valid neighboring files remain usable.
- [ ] Seek to start, middle, and near end; pause/resume after each seek.
- [ ] Change volume repeatedly; verify it persists after restart.
- [ ] Play a queue through multiple transitions, including short tracks; listen for
  cut-off or silence at transitions. Play a gapless album (a live album or DJ mix, in
  FLAC and in MP3) and listen for clicks, gaps or doubled audio at each join. Each track
  should play to its end; the next starts ~20 ms early (`HANDOFF_LEAD_MS`) to cover
  its startup on the audio device.
- [ ] Verify repeat off stops, repeat all wraps, repeat one repeats, and shuffle
  visits every queued item before starting a new cycle.
- [ ] Add next, enqueue, reorder, remove current/other items, clear queue, then
  play again. Remove a file during playback and verify the UI reports/skips it.
- [ ] Settings → Playback → Output device: switch between two devices (e.g. speakers and a
  USB DAC or headset) during playback, with the equalizer off and on; audio moves without
  a restart. Unplug the chosen device: playback continues on the default and the picker
  shows it as "not connected"; plug it back in and audio returns to it. Restart and
  verify the choice is kept.
- [ ] Radio: turn on the radio button, play a single song, and verify about ten similar
  songs are appended before it ends and that playback continues without a gap. Let it
  run through a few batches; check that artists vary and that recently heard songs are
  not repeated. Turn repeat on and verify nothing more is added.
- [ ] Smart playlists: create "Liked is yes" + "Last played not in the last 60 days";
  like and play songs and verify the list updates without reopening it. Edit the
  rules (field, operator, between, limit, sort) and check the preview count. Play
  it with radio on and verify added songs still match the rules. Delete it.
- [ ] Drag a folder from the file manager onto the window: it plays in album order.
  Drag files onto the queue panel: they are appended. Drop a file outside the library.
- [ ] Queue panel → Save: the new playlist opens with the queue's tracks in order.
- [ ] Restart the app with a non-empty queue; verify queue, current track, position,
  shuffle, and repeat restore paused. Delete a queued file before restart and
  verify it is dropped without losing the remaining queue.

## Library and search

- [ ] Add one folder, scan it, then rescan unchanged: no duplicate tracks or
  unnecessary metadata updates.
- [ ] Modify a tag and file size/mtime; verify metadata/search updates.
- [ ] Rename and move a track within the watched root; verify old path is removed
  and new path appears.
- [ ] Delete a track and a whole subfolder; verify stale search and browse results
  disappear. Disconnect/move the entire root and verify the library is retained
  until the root is available or explicitly removed.
- [ ] Add/remove a folder in Settings; verify its contents and counts update.
- [ ] Search mixed case, diacritics, non-Latin text, punctuation, slash-containing
  artist names, and multi-token artist/album/title queries.
- [ ] Run against a 50,000+ track library; search, browse, open an album, and
  compare first display latency to the automated query thresholds in
  `tests/test_library_robust.py`.
- [ ] Run `python scripts/scale_check.py` (250,000 songs); nothing should be marked slow.
- [ ] Restart with the large library; verify startup does not reparse unchanged files.

## Linux desktop integration

- [ ] In a graphical Arch-based desktop session, verify `org.mpris.MediaPlayer2`
  appears on D-Bus with correct metadata, playback state, position, repeat, shuffle,
  and volume.
- [ ] Test desktop media-key Play/Pause, Next, Previous, and Stop while the player
  is focused and unfocused; confirm competing players do not consume the keys.
- [ ] Test MPRIS calls from a desktop widget or `playerctl`, including seeking and
  changing repeat/shuffle.
- [ ] Confirm the desktop entry launches the installed app and the icon resolves.
- [ ] Test the installed Arch package on a clean machine/container and verify the
  Qt FFmpeg plugin and codecs are present.

## Last.fm integration

- [ ] Enter API credentials in Settings, restart, and verify they remain available
  without appearing in application config files or logs.
- [ ] Connect through the browser authorization flow; verify the username and
  connected state appear, then disconnect and reconnect.
- [ ] Start, pause, resume, seek, and switch tracks; verify now-playing updates
  only for the active track and seeking/paused time does not count toward a
  scrobble.
- [ ] Verify a short track scrobbles after half its duration and a long track
  after four minutes of actual listening; verify each track is submitted once.
- [ ] Disconnect networking during playback; verify a threshold-qualified
  scrobble persists across restart and is retried after network access returns.
- [ ] Disconnect the Last.fm account with queued scrobbles; verify the queue is
  retained and delivered after reconnecting.
- [ ] Test with an unavailable system keyring; verify the UI reports the failure
  and credentials/session keys are never written as plaintext.

## Themes

- [ ] Switch through all built-in themes; verify text, disabled controls, hover,
  selection, error, and accent contrast remain readable in both light and dark
  palettes.
- [ ] Change theme while browsing and while playback is active; verify the
  player, queue, dialogs, sliders, and Settings update immediately.
- [ ] Enable album-art accent mode, switch between albums with different covers,
  then play a track without artwork; verify the accent follows the cover and
  falls back to the selected theme when no art is available.
- [ ] Add a valid custom theme JSON under the displayed user theme directory,
  select **Reload themes**, and verify its colors, radius, family, and font scale
  apply live and persist after restart.
- [ ] Add malformed or incomplete theme JSON, reload, and verify the app logs
  the skipped file while the other themes remain selectable.

## Packages

- [ ] Flatpak: play MP3, AAC/M4A, FLAC and Opus files (codecs come from the runtime); add a folder outside
  `~/Music` through the folder picker; connect Last.fm or ListenBrainz with the desktop keyring; check that
  media keys, notifications and Discord Rich Presence (native and Flatpak Discord) work; the window and
  MPRIS controls show the Hallucinate icon.
- [ ] AUR: install `hallucinate` and `hallucinate-git` on a clean Arch system with `makepkg -si`; launch from
  the application menu and check playback.

## Automated coverage

The automated suite covers real FFmpeg-generated FLAC, MP3, Vorbis, Opus, AAC,
ALAC, WAV, WMA, WavPack, and AIFF playback/seek files, common tag/fallback/corrupt
inputs, player queue/session behavior, a D-Bus MPRIS session, and 50,000-row
database query performance, plus mocked Last.fm signing, authorization, listen
thresholds, and offline queue/retry behavior. Theme tests cover built-in/custom
theme loading, persistence, album-art accent selection, and live QML color/font
updates. It does not replace testing actual device media keys, live Last.fm
authorization, all user-supplied codec variants, or real APE decoding on the
target system.

## Desktop integration (0.2.0)
- [ ] Tray icon appears (KDE/GNOME with AppIndicator extension/Windows); left-click toggles the window, middle-click toggles playback, menu actions work.
- [ ] Settings → Desktop: disabling the tray makes closing the window quit; "keep playing in the tray" hides the window instead.
- [ ] `Ctrl+M` opens the mini player (main window hides); Esc / expand button restores it; closing the mini window restores the main window.
- [ ] Tab moves keyboard focus through sidebar, transport buttons, rows and album cards with a visible ring; Enter/Space activates.
- [ ] Windows media controls: play a track with cover art and check the media overlay
  (volume keys or Win+A) and lock screen show title, artist, album and artwork. Use the
  keyboard media keys and the overlay's play/pause, next, previous, seek bar, shuffle
  and repeat; Hallucinate follows each, and the overlay updates when changed in the app.
- [ ] Orca (Linux) / Narrator (Windows) announce button names (Play, Next, Queue, Lyrics…).
- [ ] HiDPI: at 150%/200% scaling covers and text are sharp and nothing clips (also `QT_SCALE_FACTOR=2`).
