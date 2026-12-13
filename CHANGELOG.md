# Changelog

All notable changes to this project are documented here. Format based on
[Keep a Changelog](https://keepachangelog.com/).

## [2.13.1] - 2026-12-13

### Changed
- Built on PySide6 and Qt 6.12.1 (from 6.12.0). Qt Multimedia 6.12.1 links the VA-API library (libva), which
  some Linux systems don't have: the AppImage points Qt at the stand-in that ships with Qt's own FFmpeg, so it
  still plays where libva is missing, and the Flatpak build fails if Qt Multimedia can't find a library it needs.
  The server image (packaging/server) installs Debian's libva, which it now needs to start.

## [2.13.0] - 2026-12-13

### Added
- Balance and mono (Settings → Sound): turn one side down, or play left and right mixed together on both, for
  hearing that's better on one side, a single earbud or speakers far apart. They run with the equalizer and
  crossfeed (on their own too), show in the signal path, go along when Hallucinate's sound is cast, and step aside
  with bit-perfect playback.
- Tags from file names: the tag editor's Fill in from the file names… reads titles, artists, albums, album
  artists, track and disc numbers and years from a pattern such as `{track} - {artist} - {title}`, where each `/`
  steps up a folder and underscores count as spaces. A preview lists what each song would get; nothing is written
  until Save, and the last one can be undone. A WAV or AIFF named only in its own info chunk keeps those names.
- Smooth order (with Sounds like this on): the queue's songs to come, or a playlist (its ⋯ menu), put in an order
  where each leads into the one that sounds most like it, by sound, tempo and key; songs not listened to yet go
  to the end. Undone from the notice, or for the queue with its Undo.

### Fixed
- With the equalizer, crossfeed, balance or mono on, a change of speed played at normal speed while the seek bar
  ran at the new one, falling further behind. That sound is now brought to time with its pitch kept.

## [2.12.0] - 2026-12-12

### Added
- Copy a playlist (or Liked Songs, or a smart playlist) to a USB drive, an SD card or any folder: laid out as
  Artist/Album/NN Title with names every drive takes, an M3U8 beside them with paths relative to it, and songs
  already there at the same size left as they are, so copying again only adds what's new. It checks for room
  first, copies each song under a temporary name until it's whole, can be stopped from the sidebar, and won't copy
  into the music folders themselves (the copies would be scanned back in).
- Measured loudness can be saved into the files' own tags (Settings → Sound, after a confirmation): ReplayGain 2.0
  tags, or R128 gains for Opus, for songs measured here that had none. Only gain tags are written, through the
  same safe save as tag edits, and the library then treats them as the files' own.
- XSPF playlists: import them, and export as XSPF (choose it in the save dialog). Locations relative to the
  playlist where the songs are below it, file URIs otherwise. A file declaring a DOCTYPE or entities is refused.

### Fixed
- A WAV or AIFF whose names are only in its own info chunk keeps them: a star rating saved into the file no longer
  adds an ID3 tag, which was read first and hid its title and artist.

## [2.11.0] - 2026-12-12

### Added
- Long files (20 minutes or more: audiobooks, DJ mixes, long pieces) pick up where they were left, with a Start
  over button on the notice; near the end, or back near the start, they start over next time. The 200 most recent
  places are kept. Settings → Playback can switch it off (which forgets them too).
- A-B loop: B (or the playback menu, or the command palette) marks where a loop starts, again where it ends, and
  once more stops it. The seek bar shades the loop. It ends a second before the song does, so it never runs into
  the next song; another song clears it, and it's off while casting (the device keeps its own time).
- Folders can be left out of the library: from a folder's menu in Folders, or Settings → Library ("Leave out a
  folder…"), or by putting a file named .nomedia in it. Their songs go at the next scan (started at once), and
  their likes, plays and playlist places are kept for if they're let back in.

### Changed
- The wake-up alarm says so when it couldn't go off because the computer was asleep, once it wakes.

### Security
- Only MusicBrainz ids (UUIDs) that ListenBrainz sends back are used in playlists sent there and in the link
  to them; the User-Agent sent to ListenBrainz gives the real version.

## [2.10.0] - 2026-12-11

### Changed
- Big libraries load faster: names in plain ASCII skip Unicode folding, which gives the same result for them,
  and each genre text is read once rather than once per song. On a 100,000-song library the background load goes
  from 2.1 s to 1.9 s; the window stays responsive throughout, as before (measured: no pause over 0.1 s).
- The seek bar can be reached with Tab: the arrow keys move 5 seconds, Page Up/Down 30, Home to the start and End
  to just before the end. With nothing to seek (live radio) it says it's disabled and Tab passes it by.
- Screen readers: the firewall commands in Settings → Casting have names, and password fields say what they hold
  (Qt reads no name out for them, only a description). A test now walks the tree a screen reader reads on every
  page, and fails if a control has no name or can't be reached from the keyboard.

## [2.9.0] - 2026-12-11

### Added
- Wake-up alarm (Settings → Playback; off until switched on): a playlist or Liked Songs, shuffled or not, starts
  at the time you choose on the days you choose, fading in from silence over up to ten minutes, without changing
  your volume. It rings only while Hallucinate is open and the computer awake; one missed by more than five
  minutes (the computer was asleep) stays quiet, and it leaves music that's already playing alone. Try it now
  plays it at once.
- Send to ListenBrainz (a playlist's or Liked Songs' ⋯ menu, a smart playlist's page; connected to
  listenbrainz.org): a private copy of the playlist there, each song matched to a MusicBrainz recording through
  ListenBrainz. Songs it can't match are left out and counted, and the toast opens the new playlist.

### Changed
- With crossfade on, the fade into the next song ends where a song's sound ends (read from its waveform), not
  after the silence some songs end with; a hidden track after a silence still plays. A switch beside crossfade
  turns it off.

## [2.8.0] - 2026-12-11

### Added
- Made for you by ListenBrainz (Discover; off until switched on in Settings → Discover, and needs ListenBrainz
  connected to listenbrainz.org): the newest Weekly Jams, Weekly Exploration and Daily Jams ListenBrainz made
  for you. Each card says how many of its songs you have; those play, shuffle, queue or save as a playlist like a
  daily mix, and its preview lists the others, each with its album (or artist) for the wishlist, and a link to
  the playlist on ListenBrainz. Asked at most twice a day and kept between runs; Check now and Forget what was
  found (Settings → Discover) cover it too.

### Changed
- Python 3.10 and 3.11 may use PySide6 6.12 again (all but 6.12.0): 6.12.1 fixes the reference to `True` that
  6.12.0 dropped on every signal emit. The release builds (Python 3.12, which that never touched) stay on 6.12.0,
  because 6.12.1's Qt Multimedia needs the system's libva, which not every system has.

## [2.7.0] - 2026-12-08

ListenBrainz, free and open, takes over what Last.fm's API now keeps for Last.fm Pro.

### Added
- Liking a song loves it on ListenBrainz, and unliking takes the love back (Settings → Scrobbling & sharing, on
  when you're connected to listenbrainz.org; servers of your own are left out). Each song is matched to a
  MusicBrainz recording through ListenBrainz, and one it can't match is left out. Someone connected already is
  told once, with Turn off.
- Like the songs I've loved on ListenBrainz (Settings → Scrobbling & sharing), as there is for Last.fm.

### Changed
- An artist page's similar artists come from ListenBrainz (the artist found on MusicBrainz), with no Last.fm key
  needed; Last.fm is asked only when ListenBrainz knows none and a key can still ask (with Pro). The switch is in
  Settings → Online & privacy, off until you switch it on, as before.
- What's new leaves out what's about a feature you've switched off.

## [2.6.2] - 2026-12-08

### Fixed
- Stopping casting to a Chromecast left the connection's reader waiting on the closed connection, where it could
  end up reading the next connection's data. It now stops with the connection.
- The web remote answered a pairing code with letters such as "é" with an error instead of "wrong code", and a
  shared song link with such a signature the same way; both are now simply refused.
- Online sources are let go at exit, after the lookups that use them.

### Changed
- Release builds use the newer upload and download actions, which check what they download.

## [2.6.1] - 2026-12-07

Last.fm asks for Last.fm Pro since 1 December 2026. A key you already have still scrobbles and shows what's
playing, without Pro. A new key needs Pro, and so does everything else Last.fm's API does: loves, importing your
Last.fm history, and Last.fm's similar artists, genres (tags) and bios, which answer "Pro Required" (error 33).
ListenBrainz needs no subscription.

### Changed
- Without Pro, Last.fm's lookups make way for the free sources: similar artists, genres and bios come from
  MusicBrainz, ListenBrainz, Deezer, Discogs and Wikipedia once Last.fm answers that they need Pro, and Discover's
  artists like yours use ListenBrainz's when Last.fm is chosen but can't be asked. Scrobbling goes on.
- Loves sync and the loves import say Last.fm needs Pro for them now, and leave your likes as they are (scrobbling
  goes on); importing your history from Last.fm says the same instead of "couldn't reach Last.fm".
- A key Last.fm turns down altogether (invalid or withdrawn) is said once, in Settings → Scrobbling & sharing with
  Try again, and not asked with again every few minutes: scrobbles wait, kept across restarts, until Try again or
  another key. The same if Last.fm ever asks for Pro to scrobble.
- Settings → Scrobbling & sharing lists ListenBrainz first and says what needs Last.fm Pro; so does the welcome.

## [2.6.0] - 2026-11-18

### Added
- Merge duplicates: Library health's probable duplicates open a review. Each set shows its copies with the best
  one picked to stay (lossless first, then the higher bitrate); click another to keep that instead, or untick a
  set that's on purpose. The copy kept gets the others' plays (added up), likes, ratings, listens and playlist
  places, then they leave the library or go to the trash. A file is never trashed when it's the last copy (one
  seen twice through a link, or when the copy kept isn't a file here), and a CUE sheet's song stays.
- Tidy up (Library health): the clean-up steps in the order that works best, each with what it found: fill in
  missing tags, merge duplicates, then organize the files.

### Fixed
- "Keep the best copies" left the extra copies' likes, plays and playlist places behind, and a CUE sheet's song
  among them took its whole album out of the library.

## [2.5.0] - 2026-11-15

### Added
- Organize files from tags: an album's right-click → Organize files…, or Library health → Organize files, moves
  songs into folders and names made from their tags ("Album Artist/Album/01 Title", or another pattern; a few are
  ready to pick). Every move is shown before anything happens, each song stays inside the music folder it's in, a
  file is never moved over another (it gets "(2)" instead), and the last organize can be undone. Likes, plays,
  ratings, playlist places and listens go with the songs, and so do their lyrics files and the folder's cover;
  folders left empty are removed. CUE sheet albums and songs on music servers stay where they are.
- Hallucinate speaks German and Portuguese (Brazil): Settings → Appearance → Language → Deutsch or Português, or
  as the system is set. The web remote follows the phone's language, region and all ("pt-BR").

### Changed
- The A–Z rail finds its letters at once on a big library (it took a moment on every sort and reload).
- Library health keeps its page while you visit others, so going back to it is instant and it checks again for
  what changed.

### Fixed
- Home's formats tile said "Other" in English whatever the language.

## [2.4.0] - 2026-11-14

### Added
- Stop after this song (#166): a tick in the player bar's ⋯ menu, E anywhere (it says which), or "Stop after this
  song" in Ctrl+K. Playback stops when the song ends instead of going on to the next; it's the sleep timer's "End
  of current track", now where it can be found.
- Middle-click autoscroll (#165), as in a web browser: middle-click a list or page and move the mouse below or
  above the click to scroll it, faster the further away; any click, the wheel or Esc stops it. Settings →
  Appearance can switch it off. The volume button's middle click still mutes.
- An A–Z rail beside long lists in alphabetical order (Albums, Artists, Songs, Genres): click or drag along it to
  jump to a letter, shown large while you do. It has a gutter of its own, so it never covers a row's buttons, and
  Settings → Appearance can switch it off.
- Home: a playlist card's right-click has Play, Shuffle and Open, an episode's its usual menu, a station's Play,
  Play next and Go to Internet radio; the random album, listening card and facts show a ⋯ for their section's
  menu while pointed at (it was right-click only).

### Changed
- Albums, Artists, Songs, Genres and Liked Songs are found where they were scrolled after a restart too
  (#164), and going back to one of them no longer sometimes lands at the top: on a big library the list hadn't
  filled in yet when its place was put back, so it couldn't get there. It now keeps trying until it can (and
  stops as soon as you scroll yourself). Settings → Appearance can switch the remembering off.

### Fixed
- Library health's fix-alls and the album editor's MusicBrainz tags saved a song at a time, each one looking over
  every album's cover first: a few hundred albums' track numbers took most of a minute on a big library before any
  tag was written. Each album's songs are now written and read back together.
- Playing a playlist from its Home card read the songs while the window waited (a moment's freeze with a few
  thousand liked songs); they're read in the background now.
- Library health: finding one kind of fix (track numbers) threw away another's found and not yet reviewed (years);
  each keeps its own until reviewed.
- Years from folder names: an album split into CD1 and CD2 folders read only the first disc's album folder.

## [2.3.0] - 2026-11-07

### Added
- Like what's playing in one click: a heart beside the song in the player bar and the mini player, or press H
  anywhere (it says whether it liked or unliked it; also in Ctrl+K). Settings → Appearance can hide the heart.
- Discover: clicking a daily mix shows its songs first, to look through before playing it, with Play, Shuffle,
  Add to queue and Save as a playlist; double-click a song to play the mix from it. Each mix card has a play
  button for playing it straight away, and its menu has Show its songs. Settings → Discover → Clicking a mix can
  make a click play it at once, as before.
- Home is yours to arrange: choose its sections and their order in Settings → Features → Home, or from a section's
  own menu on Home (⋯ or right-click: Move up, Move down, Hide this section, Customize Home…). Besides the random
  album, the listening card, the library facts and Recently added, there are new sections: Jump back in (albums
  played lately), Today's mixes (Discover's daily mixes, to look through or play), Your playlists (Liked Songs
  and the playlists you've added to lately, as cover mosaics with a play button), Most played lately (this
  month's), Continue listening (podcast episodes you've started) and Your stations; Rediscover and On this day
  can be added too. Shelves have a See all for the page with more. Reset in Settings brings back the usual Home.
- Library health: albums without a year, albums without track numbers and songs missing their artist or album
  each get a button to fix them all at once, like covers and genres. Years come from folder names ("Album (1997)")
  and then MusicBrainz (the earliest release); track numbers from file names ("01 - Title", "1-03 Title") and
  then MusicBrainz, matched by title; a missing artist or album is guessed from the folders (Artist/Album/song,
  "Artist - Album") and "Artist - Title" file names. You check and change what was found before anything is
  written, and only what's still missing is filled. Offline mode keeps it to the names.

### Changed
- Home's facts: the first tile shows this week's plays instead of the hours of music, which the line under the
  title already gives.
- Settings opens about a quarter faster: what its controls say is gathered for the search the first time you
  search, not every time the page opens, and a neon theme's options are only made while one is chosen.
- Settings, Stats, Discover and History are kept once opened, instead of being made again from nothing on every
  visit: going back to them is several times quicker (Settings 209 → 25 ms on a 20,000-song library), and they're
  as you left them.
- History and Discover no longer freeze for a moment as their results arrive: History shows its list, then its
  totals and heatmap; Discover remakes only the shelves whose songs changed, one at a time.
- History opens faster on a long listening history: its heatmap is counted by the database a day at a time,
  not a listen at a time, and the day headers' totals come for the days shown, not every day ever listened.

### Fixed
- Covers: random songs and albums could show a blank square (no ♪) in lists until you scrolled away and back,
  during a scan or long after (#115). The picture had loaded; what failed was rounding its corners on the graphics
  card (a hidden copy of each cover through a shader mask), which now and then drew nothing. Covers now come with
  their corners already round and are drawn as plain pictures: nothing in between to go blank, and lighter on the
  graphics card. The software renderer gets rounded covers too.

## [2.2.0] - 2026-11-06

### Added
- Hallucinate in Spanish: choose Español in Settings → Appearance → Language (or let it follow the system). The
  phone remote follows the phone's language as before.
- Libraries shared between your computers: switch on Paired computers can play my library (Settings → Remote &
  web) on one, and the other adds it in Settings → Music servers. Its songs join the library like a music
  server's: albums, artists, search, playlists, and they play from the first computer over the local network.
  Nothing is sent but titles, artists and the like (never a path), only paired computers can ask, a song's link
  is signed and works for a few hours, and nothing on the sharing computer can be changed from the other.
- Play on several speakers together: AirPlay speakers and Snapcast rooms, in any mix, play the same music in step
  (cast menu → Play on several together…, the phone remote's Play on, or `hallucinate cmd cast Kitchen + Bedroom`).
  AirPlay speakers start at the same moment and stay together; Snapcast rooms are held back to be heard with
  them; rooms on the same Snapcast server share one stream. One volume moves them all, and a speaker that drops
  out leaves the others playing. (Chromecasts and DLNA devices fetch songs by themselves, so they can't be kept
  in step and aren't offered.)
- Songs crossfade on AirPlay speakers and Snapcast rooms too, by the crossfade setting (and, as here, not
  between songs of the same album unless that's chosen).
- When Hallucinate quit while playing on a device, it offers that device again at the next start ("Play on
  Kitchen again?"), once it's found (Settings → Casting can switch the offer off).
- The terminal version and `hallucinate cmd cast` can choose where the music plays: `c` (or view 7) in the
  terminal, `hallucinate cmd cast Kitchen` and `hallucinate cmd cast here`; `status` says where it's playing.

### Changed
- AirPlay speakers that can't be played to (they need a password, or only take Apple's encrypted audio) are
  listed greyed out with the reason, instead of not at all.
- The background measuring for Sounds like this says so ("Measuring how songs sound…"), instead of
  "Listening to your music".
- Copy debug info says whether casting is on and to what kind of device (never its name).

### Fixed
- Choices in Settings → Discover (forgotten after, daily mixes and their size, songs you haven't played, the
  online shelves' options) and in Sounds like this snapped back to what they were: they were never saved.
  They're kept now. "Daily mixes" also reads "2 mixes" in English, not "2 mix(es)".
- When another device starts playing to an AirPlay speaker, Hallucinate notices at once and says so, instead of
  carrying on unheard for up to 15 seconds.
- When a Snapcast room is switched to something else in Snapcast's own app, Hallucinate stops casting there
  and says so (and leaves the room on what was chosen).
- AirPlay no longer checks in with the speaker while it plays (a slow answer could make the sound skip).
- The log (and so Copy debug info) no longer names the artists looked up online.
- The welcome screen pointed to a Settings section that's been renamed; it names Online & privacy and Scrobbling
  & sharing now. The tag editor's "mixed" (a field that differs between the songs being edited) is translated.

## [2.1.0] - 2026-11-06

### Added
- Snapcast: a Snapcast server's rooms appear with the other cast devices, found on the network by themselves, or
  typed in Settings → Casting for networks where servers don't announce themselves. Hallucinate sends its own sound
  (your ReplayGain, equalizer and crossfeed) to the server, every song going straight on into the next, and the
  room's speakers play in sync. The volume slider sets the room's speakers, and stopping puts the room back on what
  it was playing before. Songs on this computer play there; radio and music servers' songs are skipped with a
  message. The server takes the sound on the port after the cast port, and Settings → Casting's firewall commands
  open both.

- AirPlay: AirPlay speakers (AirPort Express, shairport-sync, and the speakers, receivers and TVs that take
  AirPlay) appear with the other cast devices. Hallucinate streams the sound to the speaker itself, lossless at
  44.1 kHz/16-bit, every song going straight on into the next; pause, seek and skipping answer at once, and the
  volume slider sets the speaker's own volume (remembered for each speaker, half way the first time). Speakers
  that need a password or AirPlay 2 pairing (recent Apple TVs and HomePods, when set to) say so instead of
  playing. Songs on this computer play there; radio and music servers' songs are skipped with a message.
- Concerts near you, on Discover (off until switched on in Settings → Discover): upcoming shows by the artists
  you play, within the distance you choose of the town or city you type in, soonest first, with a link to the
  tickets. The place is found on the map once with OpenStreetMap (only what you typed is sent); the shows come
  from Ticketmaster with a free key of your own (kept in the system keyring), asked about each artist every few
  days with only the artist's name and that point. A show only counts when the artist is among its performers;
  cancelled and postponed ones say so; Not interested hides an artist's shows. Offline mode asks nothing.
- Discover: changing a setting of one online shelf asks again only for that shelf.
- Discover: artists like yours from ListenBrainz or Last.fm can show their pictures, from Deezer (Settings →
  Discover; off until chosen, and only the artists' names are sent).

### Fixed
- Pressing play or pause while a cast song was still being got ready (Hallucinate's sound, or a converted file) is
  no longer forgotten once it's ready.

## [2.0.0] - 2026-11-06

### Added
- Discover: a page of music from your own library to find again, worked out on this computer from what you play
  (nothing is sent anywhere). Daily mixes (made fresh each day around the genres and eras you listen to, with a few
  songs you haven't played yet), forgotten favourites (albums, songs and artists you played a lot but not
  lately), deep cuts (songs you've never played by the artists you play most), albums added long ago and never
  played, and what you listened to on this day in other years. Each shelf can be hidden from its own menu or in
  Settings → Discover (a hidden shelf isn't even worked out), the whole page can be turned off in Features,
  anything can be marked Not interested (and let back in from Settings), and mixes can be saved as playlists.
  Settings: how long until something counts as forgotten, how many mixes, how long, and how many unheard songs.
- Sounds like this: right-click a song for songs in your library that sound like it (tempo, key, energy and
  timbre), to play, add to the queue or save as a playlist; radio mode can pick by sound too, or both ways. To
  know how songs sound, Hallucinate listens to about a minute of each one on this computer, at low priority and
  by default only while nothing is playing and not on battery (or any time, or only when asked), liked and most
  played songs first; nothing leaves your computer. Settings → Discover: play them as a smooth flow or most alike
  first, how many, keep the tempo close, keep to keys that mix well, the song's own artist or not, how many by
  one artist, pause, and forget what it heard. It shows with Stop in the background list, and can be switched off
  entirely in Features.
- Discover, online (each off until you turn it on in Settings → Discover; offline mode stops them): new releases
  from the artists you play (MusicBrainz; the 50 or 200 you play most, or all of them; albums, EPs, singles, live
  albums and compilations as you choose; looked up at most once a day, with a desktop notification if you want
  one), and artists like yours that you don't have yet (from ListenBrainz, Deezer or Last.fm, based on the 10, 25
  or 50 artists you play most) with 30-second previews from Deezer or Apple (the music you were playing pauses
  and carries on after). Only artist names are sent. Releases you have already, and anything marked Not
  interested, are left out. A quiet card on Discover offers them once.
- A wishlist on Discover: add new releases and artists to it, keep a note, and look for them at the store you
  choose (Bandcamp, Qobuz, Apple Music, Amazon, Discogs, HDtracks, 7digital or the web). Wishes are ticked off
  when they turn up in your library. Kept on your computer only, and in backups (Settings → Library), along with
  what you've marked Not interested.

### Changed
- Home's Rediscover and On this day shelves are off unless you turn them on (Settings → Features → Home):
  Discover has fuller ones.
- Casting with Hallucinate's sound: the song you're waiting for (the first, or one you skip to) goes as WAV, ready
  almost at once; songs got ready in the background go as 24-bit FLAC as before.
- Liked Songs and big playlists open without a pause (their length was added up in the page itself: 0.8 s for
  2,000 songs, now a few milliseconds).

### Fixed
- Covers: during or after a scan, random songs and albums could show no cover until you scrolled away and back.
  A cover not there yet (the scan was still writing it) was tried for about 18 seconds and then given up on;
  now it keeps looking, more slowly, and turns up by itself, and a cover that fails to load is tried again too.
- Casting: after a few changes to the queue mid-song, the playing song's link could be dropped, so the device
  couldn't seek in it or pick it up again after a pause.
- Casting: a next song that couldn't be got ready (a damaged file) was tried again every second while it stayed
  next.

### Security
- The casting server only lets devices something is being cast to hold a connection, and lets idle ones go
  sooner, so nothing else on the network can tie it up.
- XML from devices and podcast feeds in UTF-16 is refused (a DOCTYPE written that way slipped past the check that
  stops entity-expansion attacks; the parser's own limits still applied).

## [1.13.0] - 2026-11-02

### Added
- Bit-perfect playback (Settings → Sound): every song goes to the sound output exactly as it's stored, in its own
  sample format, with the equalizer, crossfeed, ReplayGain, crossfade, fades, speed and Hallucinate's volume set
  aside while it's on (their settings are kept). Each song's own rate is kept too: on Linux, PipeWire is asked to
  run at it (`clock.force-rate`, given back when it's switched off or Hallucinate quits); on macOS the output
  device is switched to it (and its own rate put back afterwards); on Windows the output is taken in exclusive
  mode at the song's own format (other apps are silent meanwhile; it's given back a few seconds after pausing, and
  it can be switched off). The signal path says Bit-perfect when it is, and what's converting it when it isn't.
- DSD playback done properly: .dsf and .dff files (SACD rips) are converted to PCM as they play, with the
  ultrasonic noise DSD carries filtered out (flat to 30 kHz, at least 120 dB down by 44.1 kHz) and nothing else
  changed. Choose 88.2, 176.4 or 352.8 kHz in Settings → Sound; the equalizer, bit-perfect playback, ReplayGain
  measuring, waveforms and casting all work from the converted sound, and the signal path shows the conversion.
- Gapless playback on cast devices: Chromecasts, and DLNA/UPnP renderers that support it, are handed the next
  song while one plays and go straight into it by themselves, so albums play without a gap or a pause between
  songs. It follows changes to the queue, shuffle and repeat, and the sleep timer; a renderer that can't do it
  moves on one song at a time as before.

### Changed
- Headphone correction applies an AutoEQ parametric profile exactly: its own filters (peaks and shelves), with
  their true magnitude and phase as Equalizer APO applies them, instead of a smoothed curve approximating them.
  The Equalizer lists them, and each can be switched off to hear what it does. The volume is lowered by just what
  the correction needs, so it can't clip. GraphicEQ profiles stay curves; profiles chosen before carry on as they
  were until chosen again.
- Casting with Hallucinate's sound (and songs a device can't play as they are) sends 24-bit FLAC to devices that
  play FLAC: lossless as the WAV it replaces, at a fraction of the size, and nothing cut down to 16 bits. Devices
  that don't say they play FLAC still get WAV.

### Fixed
- .dff files were recorded as "DFF" rather than DSD (their bit depth and lossless badge were missing).

## [1.12.0] - 2026-11-02

### Added
- The phone as the player: in the phone remote, Play on → This phone plays the music on the phone itself, through
  its speaker or headphones. The queue, play counts and scrobbling stay on the computer, whose controls (and the
  remote's) drive the phone; the phone's lock screen and headphone buttons work too. Songs come from the computer
  under links only that paired phone can use, and formats its browser can't play are converted for it. The cast
  menu on the computer shows the phone while it plays; This computer brings the music back.
- Handoff between computers: hand what's playing over to another computer running Hallucinate (the cast button →
  Hand over to another computer). It carries on there from the same place, with the same queue, shuffle and
  repeat, playing each song from its own library when it has it (matched by artist, title, album and length) and
  the rest from this computer, which then pauses. Computers pair once with the code the other shows in
  Settings → Remote & web, and find each other on the network while that's on; an address can be typed too.

### Security
- Handoff: the pairing key is kept in the system keyring. A computer that's handed a queue streams only from the
  computer that sent it, under a link only its address can use, which expires. Computers answer searches only
  while Remote & web takes connections from the network, and only with their name and port.

### Fixed
- The web remote, listening on IPv6 for the network, saw IPv4 devices as `::ffff:` addresses; per-address checks
  now treat the two forms as one.

## [1.11.0] - 2026-11-01

### Added
- Casting: play your music on a Chromecast, a Google or Nest speaker, or a TV, receiver or speaker that takes
  DLNA/UPnP. The cast button beside the volume (in the ⋯ menu when the window is narrow) lists this computer and
  the devices found on your network; the song carries on there from where it was. Your queue, shuffle, repeat,
  play counts and scrobbling stay here, and Hallucinate's controls, media keys, the tray, Ctrl+K and the phone
  remote all control the device. "Play here instead" brings it back at the device's place; if the device goes
  away, the music waits here, paused.
- Settings → Casting → What to send: the original files (untouched, bit for bit; the default), or Hallucinate's
  sound (ReplayGain, equalizer, headphone correction and crossfeed applied, sent as lossless WAV). Songs a device
  can't play as they are (WavPack, APE, ALAC on a Chromecast, very high sample rates) and CUE sheet songs are
  converted for it either way. The next song is got ready while one plays.
- Music server songs are relayed through this computer, so the device never sees your server's sign-in.
- The phone remote can choose where the music plays, and shows which device is playing; the API has
  `cast.devices`, `cast.search`, `cast.to` and `cast.stop`.
- The signal path says what's sent to the device, and whether anything is changed on the way.

### Fixed
- The window opens at the size it was left, maximized if it was (#153); its place on screen too, except on
  Wayland, where the desktop places windows. It's never larger than the screen it opens on.

### Security
- Casting is built on Python's standard library, with no new dependencies. Devices are found with mDNS and SSDP
  and everything they send is parsed defensively: sizes are capped, compressed names can't loop, XML with a
  DOCTYPE is refused, and a device may only point at its own address. The media server runs only while casting,
  listens only on the network that reaches the device, and hands each song out under a long random link that
  only that device can use.
- Casting only ever connects to addresses on your own network, never the internet, and offline mode stops it
  like every other connection.

### Known limits
- A cast device pauses for a moment between songs (no gapless there yet).
- If nothing plays, a firewall may be blocking the casting port (8484 by default); Settings → Casting shows how
  to allow it.

## [1.10.0] - 2026-11-01

### Added
- Hallucinate in your language: English and French, picked in Settings → Appearance → Language or following the
  system, and switched at once without a restart. Everything people read is translated: every page, menu, dialog
  and message, Library health, smart-playlist summaries, the signal path, the tray menu, What's new and the
  Afterimage terminal's replies (its commands stay as you type them). Counts use each language's plurals, dates and
  hours are written its way, and Qt's own dialog buttons follow it too.
- The web remote speaks the phone's language (the first of its languages Hallucinate has), or one picked in its
  own Settings; errors from the computer are translated on the phone.
- Rounded window corners with Hallucinate's own title bar (#151), curving around the panels inside so the edges
  follow each other. They're square when the window is maximized, full screen or in a theme with square corners,
  and Settings → Desktop can turn them off.
- A guide for translators, no programming needed: [docs/translating.md](https://github.com/Phosphene-dev/Hallucinate/blob/main/docs/translating.md). Each language is one
  file, edited in Qt Linguist or any text editor.

### Changed
- The player's buttons say what they do when pointed at (#150): shuffle and repeat say whether they're on, the
  heart whether the song is liked, and the rest their name. Play, pause, previous and next stay quiet.
- Songs with no artist or album tag show "Unknown Artist" and "Unknown Album" in the language picked.

### Fixed
- The logo sat off-centre in the collapsed sidebar (#149).
- The Windows and macOS builds left out the web remote's page, so it couldn't be opened from them.
- Library health's "Find all online" lines, the recap's chart titles and History's "the last weeks" note could run
  past their card in a narrow window.
- Settings search keywords, the terminal's help topics and a few toasts read better ("1 new listen", not
  "1 new listens").

## [1.9.0] - 2026-10-31

### Added
- Background work in one place: the foot of the sidebar shows whatever's working (a library scan, covers or genres
  being found or saved, loudness being measured, podcast episodes downloading). Collapsed it's a ring with the
  percentage and how many things are running (#146); expanded, a line and a bar. Click either for the list, with
  Stop for each.
- Safe start: if Hallucinate closed while starting (a graphics driver that crashes on the visualizer, say), the
  next start leaves out the visualizer and moving effects for that run, and a message has the button to turn them
  back on. `hallucinate --safe-mode` does it on request.
- The Afterimage terminal: `search` (or `f`) lists songs, albums and artists numbered, and `play 3`, `queue 3` or
  `next 3` picks one; `album` and `artist` play the best match by name; `tune` lists your radio stations or tunes
  in; `scan` looks through your music folders again and prints its progress as it goes.
- The web remote's queue: drag a song by its handle (or move it with the arrow keys), and swipe one sideways to
  take it out, with Undo.
- The Flatpak for aarch64 too (#130): Linux phones, ARM laptops and single-board computers. The same repository
  has both, and each release has an aarch64 bundle.
- Copy debug info names the graphics card, driver and graphics API, for reports like the blank visualizers.

### Changed
- Searching Settings shows only the matching settings in each section, not the whole section (#147). A setting's
  explanation comes with it, and searching a section's own name still shows all of it. A bar marks each match,
  Enter scrolls to the first, and Ctrl+F on Settings goes to its search.

### Fixed
- Covers in long lists went missing at random while scrolling (during and after a scan) and came back after
  scrolling away and back. A cover that failed to load once left a blank placeholder in Qt's image cache, and
  rows made again were handed that blank. Each try now asks afresh, rows try again sooner and more often, a cover
  stuck loading is asked for again, and a cover file that fails to read once is read again straight away.
- The recap's totals and counts ignored Settings → Appearance → Numbers (#145); so did counts in menus ("3 of 12"
  in Add to playlist), buttons ("Show all 24"), Library health, scrobbling, duplicate copies and the terminal. A
  test now catches a count that skips the setting.

## [1.8.1] - 2026-10-31

### Fixed
- Aurora, Halo, Waves and Neon rain showed a blank screen on some graphics cards. They used a form of a shader
  function that the standard leaves undefined (Mesa draws it, other drivers draw black); every visualizer now uses
  the defined form, and a test keeps it that way. Tunnel is brighter when the music is quiet.
- The terminal's help was hard to read: two commands to a line, broken mid-word wherever the console ended. It's
  one command per line under a heading now, with the description beside it (or below, in a narrow window), and
  the console wraps between words. `help <topic>` shows one part.
- In the cockpit, the shuffle, previous, next and repeat buttons sat higher than the play key and the volume; they
  all line up now. The hologram keeps clear of the corner readouts.
- The Flatpak wouldn't start after Flathub's KDE runtime updated ("undefined symbol ... Qt_6_PRIVATE_API"). It
  used the runtime's Qt with a PySide6 built for one exact Qt release, so every runtime update could break it. It
  now carries its own Qt, the one PySide6 is built for (as the AppImage does), and runtime updates can't break it.
- A daily check installs the published Flatpak with Flathub's newest runtime and starts it, so a runtime update
  that breaks it is caught (and rebuilt for) before you run into it.

## [1.8.0] - 2026-10-31

Covers mended for good, the web remote catching up with the app, and the terminal's second round.

### Added
- Pause when the headphones go: unplug them (or let Bluetooth drift out of range) and the music pauses instead of
  carrying on out of the speakers. Settings → Playback, on by default.
- In the web remote:
  - Lyrics on the Now Playing page, following the song line by line (the button by the sleep timer).
  - The equaliser: turn it off or pick a preset.
  - Library → Recent: what you listened to last, newest first; tap one to play it again.
- Library health:
  - Repair covers: if any covers show blank or garbled, this makes them all again. Every song's picture is read
    afresh (a full rescan) and the scaled copies are remade. Covers you chose yourself stay.
  - A Damaged covers check, listing the albums whose picture stops part way.
- Copy debug info says how the covers stand: how many, how many damaged, and the scaled copies.
- The terminal's second round:
  - `history`: what you listened to last.
  - `top week|month|year|all`: your most played.
  - `queue rm 2`, `queue mv 5 1`, `queue clear`, `queue shuffle`: change what's next.
  - `eq` / `eq <preset>` / `eq off`: the equaliser.
  - `out` / `out <n>`: where the sound goes.
  - `lyrics`: the whole text.
  - `cmds`: what you typed.
  - Short forms: `n` next, `b` back, `p` play/pause, `v` volume, `s` shuffle, `r` repeat, `q` queue, `l` lyrics,
    `t` top, `m` mute.
- Afterimage: sliders with a glowing fill and a diamond thumb, and a glowing bar by the open page in the sidebar.

### Fixed
- A cover picture that stops part way (in a song's tags, or a cover.jpg still being copied in) showed as a garbled
  or blank cover. It's passed over for the folder's cover or another song's picture.
- Covers that changed on disk during a scan kept showing the old picture until the app restarted. They're read
  again once the scan is done.

## [1.7.1] - 2026-10-30

### Changed
- The web remote shows a radio station as the app does (#138): how long you've listened, a bar that can't be
  dragged, and LIVE where the length would be.

### Fixed
- Switching from a song to a radio station said nothing while the station connected (#139). "Connecting…" now
  shows whenever a stream opens, until its sound comes, whether or not its address had to be looked up.
- A device that disconnected itself from the web remote stayed in Settings → Remote & web until you left the page
  and came back (#137).

## [1.7.0] - 2026-10-30

Afterimage: a neon-noir theme with a cockpit and a terminal for Now Playing, and the tester's eighth round.

### Added
- Afterimage, a neon-noir theme in three versions: Afterimage (loud magenta and cyan), Afterimage Quiet (the same
  look, its effects off to start with) and Afterimage Alert (warning orange). Glowing hairlines with HUD corner
  brackets on every panel, greebles on the big ones, Chakra Petch headings, faint scanlines and a vignette, and a
  glitch of torn slices when the song changes. Fonts: Chakra Petch and Share Tech Mono (SIL OFL).
- Its own Now Playing, two ways (or the usual one):
  - the cockpit: a holographic cover in a turning targeting ring, gauges for the bass, mids and highs, a sync bar
    to seek with, signal readouts, a warning strip while paused, and a title card for each new song;
  - the terminal: the song typed out, a bar of # for where you are, the spectrum in block characters, what's next,
    the line of lyrics being sung, and commands to click.
- Three visualizers of a neon theme's own: Tunnel (a warp tunnel of neon grid), Wires (a dark room strung with
  swaying cables over one pool of light, sparks running along them) and Neon rain (signs glowing through fog over a
  wet street, rain falling harder with the music).
- In the cockpit, boxed readouts in the corners like a command centre's screens: time remaining and time since
  play counted in seconds, the track number and the signal. Fog along the floor.
- The terminal grew into a console:
  - Panes you choose and order: now playing, the waveform (played part bright), the spectrum, lyrics scrolling
    round the sung line, up next, the signal path, today's stats and streak, the playing file's raw tags,
    similar artists and your library (`whoami`), and a log. Pin them with `pin`/`unpin` or in Settings.
  - A prompt to type into, beside the panes in a wide window and below them otherwise: `play <search>`,
    `queue <search>`, `next <search>`, `vol 50`/`vol +5`, `seek 1:30`/`seek +10`, `shuffle`, `repeat one`, `like`,
    `sleep 30`, `radio`, `phosphor amber`, `theme <name>`, `cockpit`, `exit` and more (`help`). Any pane's name prints
    it once. ↑ and ↓ bring back earlier commands, Tab completes. The commands are the web remote's own.
  - A short start-up sequence when it opens (Settings can turn it off), green or amber phosphor or the theme's
    colour.
- The window's one-key shortcuts (Space, arrows, N, P, M, Q…) stay out of the way of any text field you're typing
  in, not only the search box.
- Settings → Appearance in a neon theme: the Now Playing view, the cockpit's colours (the theme's or the cover's),
  and scanlines, glitches, HUD details and title cards, each on or off. Reduce motion stills it all.
  None of it is loaded in any other theme.
- Covers as a spinning record (#135): Settings → Appearance → "Covers in the player bar and mini player" makes them
  round records that turn while the music plays and stop where they are on pause. The web remote has it too
  (Settings → Spinning record), for its player and Now Playing.

### Fixed
- Some covers showed as a blank square, or with a grey or garbled band along the bottom, and stayed that way. Two
  views asking for the same cover at once could leave a half-written picture in the cover cache. Each now writes its
  own file, and a cut-short one already in the cache is noticed and made again.
- A paired device's details ran out of their box in Settings → Remote & web with the queue open (#133); they wrap.
- Collapsing the sidebar, the Playlists, Settings and Expand sidebar icons jumped right and slid back; they (and
  the logo) now stay put as it narrows.
- Importing from Strawberry or Clementine failed when the path to its library had "?", "#" or "%" in it.
- A podcast feed could slip an entity declaration past the check for one by putting enough comments before it;
  the whole feed is checked now. Shows found by search only keep web pictures.
- Afterimage: the title card and the terminal's log could show the song before the new one; album cards are square
  in it like everything else; Settings has "Reset these options" for it.
- After disconnecting a device in the web remote, the song's cover still showed behind the pairing form (#134).

## [1.6.3] - 2026-10-30

The tester's seventh round, and the web remote grows up.

### Added
- Internet radio and podcasts in the web remote (#128): Library → Radio tunes in to your stations, and
  Library → Podcasts opens a show to play an episode from where you stopped, play it next or queue it. They show
  when the app has them switched on.
- A Settings page in the web remote: light, dark or automatic (#123), the page it opens on, keeping the screen on
  while playing, the cover-coloured background, and Disconnect this device (#125). These are kept in the browser.
- An accent colour of your own (#129): the + beside the accent swatches opens a colour picker (a
  saturation/brightness square, a hue strip, red, green, blue and hex), shown live, with your recent colours.

### Fixed
- Results in the command palette (Ctrl+K) couldn't be clicked (#119); only the keyboard worked.
- The web remote's play button never switched to pause (#124).
- The queue button in the player bar had no tooltip (#127).
- The queue's "⋮⋮" looked like menus that did nothing (#126). It's a reorder handle: now a grip that shows on the
  row you point at, with a tooltip (drag it, or use Alt+↑ / Alt+↓).
- The sidebar's rescan bar drew its progress from where an earlier scan's sweep had stopped, and expected the
  wrong number of files (#131).
- Genre pages scrolled in jerks with a lot of songs (#121): the songs are now made as they scroll into view.
- The web remote's pairing form was oversized (#122).

## [1.6.2] - 2026-10-28

The tester's sixth round.

### Fixed
- The mouse wheel still didn't move Home's album shelves on the tester's desktop (#109), whatever the setting.
  Each shelf now takes the wheel itself, the way every platform delivers it, before the page does.
- A hovered album cover was still cut off at the top on Home (#110): a sideways list placed its cards at its
  very top, past the room made for them. The cards now sit below that room.
- Some songs showed no cover in song lists until their album was opened (#115). Songs read before their album's
  cover was found now take the album's cover after every scan, and a cover that fails to load shows ♪ and is
  tried again instead of staying blank.
- The selection bar flickered while the window was resized (#117): each step tried the full layout again. It
  now remembers how wide each layout is and goes straight to the one that fits.

### Added
- The selection bar steps aside while Now Playing is open and comes back after, the selection kept (#116).
- The sidebar's logo rocks along an arc when you point at it (#118); reduced motion keeps it still.

## [1.6.1] - 2026-10-27

The tester's fifth round: Home's shelves move with the wheel and by dragging again, the selection bar and Now
Playing fit any window, and long titles scroll.

### Fixed
- Home's album shelves couldn't be moved by dragging with the mouse (#109): since 1.6.0 a drag selected the albums
  instead. In a row that scrolls sideways a drag moves the row again (dragging a selected album still carries
  the selection to a playlist or the queue).
- The mouse wheel over a shelf now moves its albums (#109) when the turn starts over the shelf, while a page
  scroll already under way carries on past it, so scrolling down Home doesn't stop at every shelf. Settings →
  Appearance → "Wheel over a row of albums" can make it always move the row, or leave it to the page.
- Pointing at an album on Home cut off the top of its cover as it lifted (#110); the lift and glow now have room.
- The selection bar's last actions were off its end in small and in large windows, with nothing to say so
  (#111). It now shortens its labels and moves the less used actions into More until it fits (and the wheel
  and arrows scroll it if even that's too wide).
- Now Playing's text and controls ran off a small window (#113). Less needed lines make way first (genres, the
  rating and signal path, the album line), the title gets smaller, lyrics take the height that's left, and in a
  narrow window the cover steps aside for the controls.
- Show in folder did nothing in the Flatpak for recap cards and spectrograms (#95): the portal won't open files
  the app can write to. The Flatpak now asks the file manager directly first.

### Added
- Long song titles glide to their end and back while playing, in the player bar and the mini player (#112),
  starting over with each song and stopping when paused. Settings → Appearance → "Long song titles": while
  playing, only when pointed at, or not at all; reduced motion keeps them still.

### Changed
- The dock and taskbar menu no longer has Quit (it sat oddly among the dock's own entries); the tray menu keeps it.
- Releases: point releases build the AppImage, Flatpak and Windows installer; macOS and the .deb/.rpm come with
  major releases, and the website's links go to the newest release that has them.
- The Flatpak may talk to the file manager (`org.freedesktop.FileManager1`), for Show in folder.

## [1.6.0] - 2026-10-27

Select anything, from anywhere: songs, albums, artists, genres, composers, playlists, queue entries, history,
folders, episodes and stations, with Ctrl/Shift+click, Ctrl+A, Shift+arrows or a drag of the mouse. Plus the
tester's fourth round of fixes and requests.

### Added
- One selection for the whole app. Ctrl+click adds or removes an item, Shift+click takes everything between,
  Ctrl+A takes the whole list, Shift+arrow keys extend it, Ctrl+Space toggles the focused item, and Esc clears it
  (with Undo). A selection gathers across pages: pick songs on one artist page and albums on another, then act on
  them all at once.
- Drag with the mouse across a list to select what you pass over. Start the drag on something already selected
  and you carry the whole selection instead: drop it on a playlist or Liked Songs in the sidebar, or on the queue.
- One selection bar with each kind's own actions: play, play next, add to the queue or a playlist, like,
  remove from a playlist or the history, delete playlists, remove queue entries or play them next, and the
  same for episodes and stations. Right-clicking a selected item opens the menu for the whole selection.
- Add to playlist menus tick the playlists a song is already in, and show "(2 of 5)" when some of the selection
  is there. Choosing a ticked playlist takes the songs out again (#101).
- The sidebar's playlists can be sorted: by name either way, newest or oldest, recently added to, most songs,
  or your own order (right-click → Move up / Move down) (#103).
- The mouse wheel can move Home's album shelves (#105): Shift+wheel always does, and Settings → Appearance →
  "Wheel over a row of albums" can make the plain wheel move the row first and the page at its end. Back and
  forward buttons show over a shelf while the pointer is on it (can be switched off). Search results and Stats
  rows too.
- Right-clicking Hallucinate in a dock or taskbar offers Play/Pause, Next, Previous, Mini Player and Quit, as
  the tray menu does (#106). The actions start Hallucinate when it isn't running. `hallucinate --mini-player`
  and `hallucinate --quit` join `--play-pause` and friends.
- Large numbers are grouped: 12,345 songs (#107). Settings → Appearance → Numbers chooses how: as your language
  writes them (the default), 12,345, 12.345, 12 345 or 12345.
- Settings → Playback → Output sample rate, for the signal path: find out from PipeWire (the default), the
  output follows each song's rate, or it's fixed at the device's rate.
- Settings → Library → Playlists and selecting: what to do with songs already in a playlist (leave them out,
  ask, or add them again), the sidebar's playlist order, whether a selection stays after you act on it, and
  whether dragging across a list selects.
- Keyboard access to the genres list, history rows, radio stations and folder tiles.

### Fixed
- A song could be added to a playlist it was already in (#100). Songs already there are now left out and you're
  told how many; a setting can ask each time or add them anyway.
- History and Recap said "Not in library" for songs you have (#104): listens imported from Last.fm or
  ListenBrainz before the library was scanned, and plays of a folder removed and added again (which the Flatpak
  gives a new path) now find their songs by artist and title after every scan. A play's likes, ratings, play
  count and playlist places come with it.
- Searching for a title made only of symbols (such as "!!!" or "÷") found nothing (#102).
- The signal path called a 44.1 kHz song "Processed" on a 48 kHz output even when PipeWire switches the output
  to 44.1 kHz. It now reads PipeWire's allowed rates (the live setting, or your `pipewire.conf.d`) and says when
  PipeWire switches. Steps that leave the sound alone are now shown in the accent colour, as "Untouched" is,
  and steps that change it in grey.
- Settings: clicking the last two entries of the jump list didn't light them up, because the page can't scroll
  far enough to bring them to the top (#99).
- Show in folder in the Flatpak (#95): when the file manager won't select the file, it opens the folder instead.
- Ctrl+click on an artist page's songs didn't select them.

### Changed
- The Flatpak can read `~/.config/pipewire` (read-only), for the signal path's sample rates.
- History follows the library: it re-reads when songs come and go.

## [1.5.1] - 2026-10-26

Hallucinate for more Linux distributions: a .deb, an .rpm and a Nix flake.

### Added
- A `.deb` (Debian, Ubuntu, Mint…) and an `.rpm` (Fedora, openSUSE…) on every release. They install the same
  bundled Python and Qt as the AppImage under `/opt/hallucinate`, with a `hallucinate` command, a menu entry and
  icons. Before a release, each is installed, started, made to decode every test format and removed again on
  clean Ubuntu 24.04 and 22.04, Debian 12, Fedora and openSUSE Tumbleweed systems.
- A Nix flake: `nix run github:Phosphene-dev/Hallucinate`, or add it to a NixOS or Home Manager configuration.
  Built against nixpkgs' own PySide6 and Qt; CI builds and starts it on every change.
- Copy debug info says which package it's running from (deb, rpm or nix).

### Fixed
- Started from a folder that holds a folder named `hallucinate` (the source code, say), the AppImage and its
  analysis helper ran that code instead of their own.
- The analysis helper (waveforms, ReplayGain, the spectrum analyzer) couldn't start when PySide6 is found
  through a launcher script rather than `PYTHONPATH`, as on Nix. It now gets the app's own module path.

### Changed
- Nix copies don't run the update check: Nix updates them.
- The README covers choosing when a song is scrobbled, and sending listens to your own ListenBrainz server;
  the website lists the Genres page, the spectrum analyzer and the new Linux packages.
- CI: package downloads time out and retry instead of hanging, and test jobs get 25 minutes.

## [1.5.0] - 2026-10-26

The tester's third round: a Genres page, a spectrum analyzer, and fixes for adding to playlists, Show in folder
in the Flatpak, and a two-minute freeze opening Composers in a big library.

### Fixed
- "Add to playlist" in a song's, album's or collection's menu added nothing (#92): the playlist items looked for
  the songs in the wrong menu. Now it adds them, and says so.
- Opening Composers on the Artists page froze the window for minutes in a big library (#90: 4,000 composers took
  two minutes here). The view now reads from a list Python prepares in the background, in both orders: it
  opens in a fraction of a second.
- The pages promise that songs appear as they're found, but during a first scan (or one bringing in a folder just
  added) they came only at the end (#91). The library now refreshes every few seconds while such a scan runs,
  spaced out further in a big library.
- "Show in folder" did nothing in the Flatpak (#95): the sandbox can't open a folder the way Qt asks. It now asks
  the desktop portal to show the song, selected in its folder; outside the Flatpak the file manager is asked to
  select it too (Nautilus, Dolphin, Nemo, Thunar…), and the folder simply opens where none answers.
- The Flatpak couldn't save recap images (#89): they now go to Pictures/Hallucinate, the one folder in
  Pictures it may write to, with "Show in folder" once it's saved.
- The + on a song added it to the queue without a word, so it looked like nothing happened (#93). It now says
  the song was added, and shows "Add to queue" on hover.

### Added
- A spectrum analyzer (#96): "Spectrum analyzer…" in a song's menu, or the player's ⋯ menu for what's playing,
  opens its spectrogram in a window, as Spek draws it: time across, frequency up to half the file's sample rate,
  loudness in colour from -120 to 0 dB, and the format beside the title. A lossy file's cut-off (often 16 or
  19 kHz) or an upsampled "hi-res" file shows at a glance. Decoded in the background helper, so a damaged file
  can't hold up the window; "Save image" keeps a PNG in Pictures/Hallucinate.
- Scrobble to a server of your own: ListenBrainz can point at anything that speaks its API (Maloja, Koito,
  Multi-Scrobbler…), in Settings → Scrobbling & sharing. The server is remembered, so listens and the token keep
  going there after a restart; an unencrypted address outside your own network is flagged.
- A Genres page in the sidebar (#88): every genre in your songs' tags, A–Z, by songs or by plays, with a filter.
  A tag naming several genres ("Pop; Indie; Rock") counts for each. Pick one and every song tagged with it is
  listed beside it (in album order, by title, artist, year, plays or date added), with Play, Shuffle and the
  genre's albums and artists a click away. On a narrow window it shows the list, then the songs.
- "Add to playlist" in the player's ⋯ menu, for the song that's playing, with "New playlist…" too (#94).

### Changed
- The signal path keeps the accent colour for "Untouched": a step that changes the sound is marked in the grey of
  "Processed" (it was the accent, which read as the good news).
- The tray menu's items are in title case, like other apps' tray menus (Mini Player, Go To, Internet Radio).

## [1.4.1] - 2026-10-26

Scrobbling choices from the tester's report, and the AppImage's icon in docks.

### Added
- When a song is scrobbled to Last.fm, and when it counts as a listen on ListenBrainz, can each be chosen:
  Last.fm's rule (half way, or 4 minutes), a quarter, half (however long), three quarters, 90%, or at the end.
  Settings → Scrobbling & sharing.
- The AppImage's icon in docks and taskbars: on Wayland a dock finds it through the launcher matching the
  window, and a launcher AppImageLauncher or Gear Lever writes has a name of its own, so the dock showed none.
  Hallucinate now takes the name of whichever launcher starts it. With none at all, it offers once to add one
  (also in Settings → Desktop), and keeps it pointing at the AppImage if that's moved.
- "Scrobbling now" on Last.fm (and "Playing now" on ListenBrainz) as a song starts can be switched off, so the
  profile shows only finished scrobbles.

## [1.4.0] - 2026-10-26

The second round of tester feedback: even mouse-wheel scrolling, the tray icon in the Flatpak, a crash fix for
systems with PipeWire installed but not running, and many new settings.

### Fixed
- Hallucinate crashed on start where the PipeWire client library is installed but no PipeWire server runs (a
  server, a container, a Proxmox LXC): Qt picked its PipeWire backend anyway. It uses PulseAudio then, which also
  starts cleanly with no sound server at all; Copy debug info says which it chose.
- Making the window narrower and wider again left album, playlist, podcast and history pages scrolled part way
  down, the cover cut off at the top, though nobody had scrolled. A page at the top now stays there.
- The Flatpak logged "Failed to connect to pipewire instance: Host is down" at every start (it only reaches
  PipeWire through its PulseAudio socket); it now goes straight to PulseAudio.
- The signal path popup let the page behind show through its text. It also says why a song is "Processed" and
  what would leave it untouched: a 48 kHz output resamples 44.1 kHz songs (PipeWire can switch rates), and a
  volume under 100% scales the samples.
- With offline mode on, Last.fm's Connect button only went grey, with no word why (ListenBrainz said so). It now
  says offline mode is on and where to turn it off, both Last.fm and ListenBrainz show a note while it's on, and
  saved API credentials show as saved.
- The queue's Export and Save buttons were cut off in a narrow queue panel; the buttons now wrap under the title.
- Mouse wheel scrolling was slow and uneven (about 70 px a notch, quick notches lost, high-resolution wheels such
  as the Logitech G502 X moving less than half as far). Every notch now moves the same distance and quick notches
  add up; touchpads keep their smooth scrolling. Settings → Appearance → Scroll speed sets how far.
- The Flatpak had no tray icon: the sandbox couldn't reach the desktop's tray (StatusNotifierWatcher). It can now,
  so "Keep playing in the background" leaves an icon in KDE's tray, GNOME's AppIndicator extension, Waybar and
  others.
- A tray that starts after Hallucinate (Waybar or a panel still loading at login) got no icon; Hallucinate now
  looks again for a couple of minutes. The icon stays while the window is open.

- The first start after an update reads every music file again for what the new version stores; it now leaves
  the window time between files, so it stays smooth while that runs in the background.

### Security
- Podcast feeds and OPML files that declare XML entities (the "billion laughs" trick, which makes a few bytes
  expand into gigabytes) are refused before they're parsed.

### Added
- The web remote, `hallucinate cmd` and the terminal player show E and Hi-Res too; an album's format line says
  its bit depth.
- The Hi-Res badge can be a gold M ("Master", with "Master (Hi-Res)" and the bit depth on hover) instead of the
  "Hi-Res" pill: Settings → Appearance.
- The mini player follows the built-in title bar (no frame; drag it by its background) and its volume icon takes
  the wheel and a middle click.
- Crossfade leaves an album's songs gapless, as the album runs (a live album, a mix); Settings → Playback can
  crossfade them too.
- Fade on pause and play (Settings → Playback: off, quick, gentle or slow); pressing play while it fades out
  brings it straight back.
- Volume step (1–10% per wheel notch or arrow key) and a maximum volume, for a loud amplifier: Settings →
  Playback. Every volume wheel (player bar, Now Playing, the deck) now moves by the same step.
- Startup choices: start playing where it left off (Settings → Playback), and which page it opens on, or the
  one it was left on (Settings → Desktop).
- Library scanning can be quieter: switch off the scan at every start, or watching the folders for changes
  (a slow network disk, a huge library); Rescan always works.
- The ambient backdrop drifts only while music plays (switchable), and the visualizer can run at full speed,
  slower or not at all while the window is in the background (Settings → Appearance).
- An optional C badge for clean (edited) versions, beside the E for explicit.
- Settings lights the section you're in, in the list at the top.
- Track-change notifications skip songs that change while Hallucinate's window is in front (it shows them
  already); Settings → Desktop can send them every time.
- The built-in title bar's buttons can go on the left (close first). It's now on by default only where the
  desktop leaves window frames to the app: GNOME on Wayland and tiling compositors (Hyprland, niri, Sway). KDE,
  COSMIC and X11 desktops (Cinnamon, XFCE, MATE) keep their own frames unless you switch it on.
- The tray icon's menu has Go to, with the sidebar's pages: it brings the window back on that page.

## [1.3.0] - 2026-10-25

The first round of tester feedback: fixes for closing the window and notifications, badges for explicit and Hi-Res songs, a built-in title bar and better volume controls.

### Added
- A title bar built into the window (on by default on Linux, where Qt otherwise draws its own plain one):
  drag the top of the window or the sidebar's name to move it, double-click to maximize, and round minimize,
  maximize and close buttons beside the search. The minimize button can be hidden, and Settings → Desktop goes
  back to the system's title bar.
- Badges on songs: an E for explicit songs (from the files' iTunes advisory or EXPLICIT tags) and Hi-Res for
  24-bit and higher lossless files, in song lists, the player bar and Now Playing. Optionally every song's bit
  depth and sample rate too (Settings → Appearance). Also read from OpenSubsonic and Jellyfin servers; smart
  playlists can match on bit depth and explicit. Songs already in the library get both at the next scan.
- The volume icon takes the mouse wheel (5% a notch) and mutes on a middle click. Now Playing has one too: a
  click opens a slider above it. In a narrow player bar the icon opens the same slider.
- "Keep playing in the background" when closing the window: it hides, and opening Hallucinate again brings it
  back (it says so once when there's no tray icon to find it by).

### Fixed
- "Ask every time" when closing the window did nothing: the window stayed open and nothing asked. (Its answer
  reached the window as `true` instead of "ask".) On Hyprland and other desktops without minimize or a tray it
  also used to quit without asking.
- Track-change notifications never showed with strict notification daemons (mako, dunst, swaync, GNOME's): the
  request went out with the wrong argument types. They now show the album and cover, and a new song replaces
  the last notification instead of stacking.
- The name field of the new playlist, rename and save-queue dialogs stuck out of the dialog.
- The lyrics side panel's lines ran right up against its left edge; Now Playing's lyrics get room around them
  too. The command palette's rows were off-centre for the same reason.
- The visualizer page and the cover glow on album, artist and podcast pages had square corners in a window of
  rounded ones.

## [1.2.0] - 2026-10-25

Retro themes and the Deck, Hallucinate on a server without a window, and the command line and terminal version.

### Added
- Hallucinate without a window: `hallucinate --headless` for a home server, a NAS, a Raspberry Pi, a container
  or a Proxmox LXC. It plays through that machine's sound output and is driven from the web interface,
  `hallucinate cmd` or `hallucinate tui`; `hallucinate --pair` prints a pairing code for your phone. The library,
  history, scrobbling, ReplayGain and music servers all work as in the app. There's a container image
  (`packaging/server/Dockerfile`), user and system services for systemd, and a guide with Proxmox steps
  (docs/headless.md). It stops cleanly on SIGTERM.
- `hallucinate cmd`: every web remote command from the command line: what's playing, playback, volume, seek,
  shuffle, repeat, radio mode and the sleep timer, the queue, search, playing albums, artists, genres, composers
  and playlists by name, likes and ratings, a rescan, and the web interface's settings and paired devices.
  `--json` for scripts.
- `hallucinate tui`: a full-screen player in the terminal (or over SSH): what's playing with a progress bar, and
  the queue, albums, artists, playlists, liked songs and search, all from the keyboard.
- Retro themes: Hi-Fi Deck (gunmetal and amber) and Beige Box (an old PC's grey-beige and navy). The whole app
  takes the look: square corners, raised panels and buttons, sunken fields, drop-downs with their own button,
  white-well checkboxes, block slider thumbs, dialogs with a title bar, menus and the open page marked in solid
  accent, the pale yellow tooltips of old desktops, dot-matrix headings, solid panels and no glows. The Recap
  card becomes a blue screen. A theme file can ask for this look with `"style": "retro"`.
- The Deck: Now Playing as a 90s hi-fi front panel, the default in a retro theme and a button away in any
  other. The cover is a cassette label, the reels turn and the tape winds as the song plays; a glowing display
  shows the time in seven-segment digits (click it for the time left), the track number, a scrolling title in
  fourteen-segment letters and the format; a spectrum analyser with falling peaks and two VU meters move with
  the music; chunky keys, a volume knob and a tape slider control it. Its display comes in amber, green, blue
  or red, with an optional CRT look; motion stops with Reduce motion. Fonts: DSEG and VT323 (SIL OFL).
- The web interface can be told other names it answers to (a reverse proxy, a DNS name):
  `hallucinate cmd remote --host-name music.example.lan`.

### Fixed
- A first start no longer logs that the playback session couldn't be restored (there isn't one yet).

## [1.1.0] - 2026-10-25

A web interface and phone remote, and a security pass.

### Added
- Web interface and phone remote (Settings → Remote & web). Open Hallucinate in a browser on your phone,
  tablet or another computer to see what's playing, control playback, volume, shuffle, repeat, radio mode and
  the sleep timer, edit the queue, browse albums, artists, genres and playlists, search, like and rate. It can
  be added to a phone's home screen like an app. Off until you switch it on; it listens on this computer only
  unless you allow your network, and only devices you pair with a one-time code (good for five minutes) can
  use it. Paired devices are listed and can be removed. It can't read your files or their paths, edit tags,
  delete anything or change settings.

### Security
- Every release now has one `SHA256SUMS` covering all its downloads (it used to cover the AppImage only),
  signed with the project key that also signs the Flatpak, and GitHub's signed build provenance for each file.
  The README explains how to check a download; the website serves the public key.
- The AppImage build installs its packaging tool at exact, checksummed versions, and CI checks the release
  builds' pinned dependencies for known vulnerabilities too.
- Desktop notifications show a song's title and artist as plain text: notification daemons read the body as
  markup, so tags could format it or add links.

### Fixed
- Last.fm links for similar artists with "+" or "/" in their name (Florence + the Machine, AC/DC) opened the
  wrong page.
- The Flatpak build in CI and releases works on GitHub's newer runner image.

## [1.0.0] - 2026-10-23

Hallucinate 1.0: composers and classical works, tempo and key, playlist folders, server songs kept on your
computer, similar artists, and search that forgives typos.

### Added
- Composers, works and movements. Composer (every one a song credits), work and movement are read from the tags
  (and a CUE sheet's SONGWRITER), and can be edited under More fields in the tag editor. Artists → Composers
  lists who wrote your music; a composer's page shows their works with the movements in order ("III. Allegro"),
  their other songs, the albums they're on and who performs them. Album pages, a song's menu, search and Ctrl+K
  link to composers.
- Tempo and key (BPM, and the key as Am, F#, 8A…) are read from the tags and can be edited. Songs sort by
  composer or tempo (shown beside the album), and smart playlists can use composer, work, key and tempo, with
  Slowest first, Fastest first and Composer orders.
- The first time 1.0 opens your library it reads every file once more, for these tags; it carries on in the
  background, and the library can be used meanwhile.
- Search forgives a typo: when nothing matches what you typed, it shows results for the closest words in your
  library ("radiohed" finds Radiohead) and says so.
- Playlist folders: right-click a playlist → Move to folder groups playlists (smart ones too) in folders in the
  sidebar, which open and close; a folder can be renamed or ungrouped. Backups keep them.
- Music servers: Keep on this computer (right-click an album, playlist, artist or song) downloads a server's
  songs so they play without it, in offline mode too. A download that stops carries on later; Settings → Music
  servers shows what's kept and removes the copies.
- Similar artists from Last.fm on an artist's page (switch it on in Settings → Online & privacy; needs the
  Last.fm key): the ones in your library to open or Play a mix of, the rest to look up on Last.fm.
- Search finds songs by their genres too (a song named for the words still comes first). The search index
  is built again once, in a second or two, the first time this version opens the library.
- Songs sort by Most played or Recently added; the Artists page sorts A–Z, by most songs, most played or
  recently added (a drop-down now, as on Songs).
- A genre can be renamed from its page's ⋯ menu (or right-click a genre): the new name is written to every
  song with it. Renaming it to a genre you already have joins the two.
- Playlists: Make a copy and Remove repeats (each song kept once, where it first comes), in a ⋯ menu with
  Export, Rename and Delete; the header shows how long the playlist lasts.
- Queue: Shuffle mixes up the songs still to come, once, with Undo (shuffle mode stays off).
- Sleep timer: End of this album.
- Songs page: Shuffle plays the songs shown (all, or those the filters leave) in a random order.
- Search: Play all plays every song found.

## [0.9.9.9] - 2026-10-18

A top-to-bottom pass: a calmer Settings page, and fixes and small additions all over.

### Changed
- Settings is easier to take in. Options people rarely need sit in subsections that open and close (closed
  at first, remembered, and opened by the Settings search when what you look for is inside): sidebar order,
  theme files, ReplayGain details, podcast timing, library file and import options, genre and bio sources,
  the Last.fm API key and history import. Internet & sharing is now Online & privacy (offline mode first) and
  Scrobbling & sharing; Discord's setup shows once it's switched on. Library lists your folders first.
- An artist's About options are in a ⋯ menu (or right-click the bio) instead of a row of buttons.
- The equalizer lowers its overall level by its biggest boost, so boost presets can't distort.

### Added
- A text size choice (Settings → Appearance → More appearance options).
- Mute: click the volume icon or press M.
- Queue: Delete removes the focused song (with Undo), the time left is shown, and Clear upcoming.
  Sleep timer: +15 minutes.
- Menus: an artist page and a genre page have a ⋯ menu (play next, add to queue or a playlist); the album
  menu has Shuffle, Like all, Go to genre and Show in folder; several selected songs can be removed from a
  playlist at once, with Undo.
- Song rows link to their artist and album. Search and Ctrl+K find genres; Ctrl+K also has smart playlists,
  Back and Forward, Find duplicates, Go to what's playing and Like this song. The Artists page sorts A–Z or by
  most songs.
- Smart playlists: "is empty" and "is not empty", and track and disc number rules.
- Scrobbling shows what's waiting to be sent, what the service turned down and why, with Send now.
- Music servers: Sign in again when a server turns the saved password down (your playlists and plays for
  its songs stay).
- Podcasts: Download all unplayed; downloads resume where they broke off, also after a restart.
- Lyrics: Search again.

### Fixed
- Library:
  - Restoring a backup dropped listening history imported from Last.fm or ListenBrainz.
  - A folder the scan couldn't read for a moment lost its songs from the library.
  - Moving or renaming files lost their likes, plays, ratings and playlist places. They now keep them.
  - Albums ripped into CD1/CD2 folders now show as one album.
  - Compilations counted once per artist in Stats and Recap.
  - Library health counts stopped at 1,200.
  - Trashing one song of a CUE sheet left its file's other songs behind.
- Smart playlists:
  - "Liked not in the last N days" listed songs never liked.
  - A random smart playlist reshuffled after every play.
- Playback:
  - Play next was ignored with shuffle on.
  - The window could go silent if the equalizer's output failed. It now plays on without the equalizer.
  - Stop on a CUE-sheet song went back to the start of the whole file.
  - Seeking live radio restarted it.
  - A sound device change made while paused could be missed.
  - The resume position was lost when the disk was slow to answer.
  - Removing the last, playing song replayed the one before it.
- Scrobbling:
  - One scrobble the service turned down blocked every scrobble behind it.
  - ListenBrainz counted a song after 30 seconds instead of half the song or four minutes.
  - Repeat-one wasn't scrobbled again on Last.fm.
  - Saving to the system keyring could freeze the window.
- Music servers: a wrong password was retried every few minutes for good.
- Podcasts: a temporary redirect could replace a feed's address.
- Offline mode now also stops a stream that's playing, pauses downloads and stops the radio's title checks.
- Keyboard:
  - Back from a search result went past the search.
  - Focused song rows showed nothing.
  - Arrow keys and Space didn't work on some lists.
  - Artist cards couldn't be reached by keyboard.
  - The welcome screen let keys through to the app behind it.
- Settings dropdowns stopped following changes made elsewhere (Ctrl+K, dialogs, the system theme).
- Clicking a lyric line ignored the timing offset.
- "1 songs".

## [0.9.9.8] - 2026-10-18

Browse by genre.

### Added
- Every genre has a page: its albums, its artists, its most played songs, and the genres that go with it, with
  Play all and Shuffle. A song counts for each of its genres, so an album tagged "IDM; Ambient" is under both.
- Genres are links: click one on an album page, on an artist page, in Now Playing, or from a song's right-click
  menu ("Go to genre") to open its page.
- Albums → Genres: every genre as a tile with one of its covers, by most songs or A–Z.
- Songs can be sorted by title, artist, album, genre or year (the order is remembered). Sorted by genre, each
  row shows the song's main genre.

## [0.9.9.7] - 2026-10-18

Albums can have several genres, genres can come from Discogs and Last.fm too, artist pages have bios, and
pages stay readable on ultrawide screens.

### Added
- Several genres per album, the main one first ("IDM; Ambient; Electronic"). They're written to the files as
  separate genres, so other players see them too, and a genre text another program wrote with separators
  ("Rock/Pop") counts as the same list.
  - Filtering songs by genre, and smart playlists with "Genre is …", match any of a song's genres.
  - The album page shows all of an album's genres and the artist page their top three. Settings → Library
    switches either back to the main genre only, and switches on every genre for the playing song.
  - Find online in the tag editor and Find all in Library health suggest up to three genres. Click the
    genres found to add or remove them, or type your own; the first is the main one.
- Discogs and Last.fm as genre sources, next to MusicBrainz. Discogs needs a personal access token
  (Settings → Internet & sharing, kept in the system keyring) and gives its specific styles first, then its
  broad genres. Last.fm uses the API key set up for scrobbling, and only its tags that are real genres
  (on MusicBrainz's genre list, and tagged by enough people) are used. Genres the sources agree on rank
  higher. As before, only albums without a genre are looked up, and nothing is written until you've
  checked it: genres you set yourself are never replaced.
- Artist bios on the artist page, from Wikipedia (found through MusicBrainz, so a band isn't mixed up with
  a film of the same name), Last.fm or Discogs. Choose where bios come from in Settings (all three in turn,
  or only one), or for one artist on their page, or write your own, which is always shown instead. Your own bios are in backups. Looking bios
  up when a page opens is off until you switch it on (Look up on the artist's page asks once).
- The first-run welcome has a step for choosing what's on: internet radio, podcasts, music servers, lyrics,
  the visualizer and the optional pages, and what may go online (lyrics, artist bios, update checks, or
  offline mode for nothing at all).

### Changed
- On ultrawide (21:9, 32:9) screens, pages of cards and text keep to a readable width, centred, instead of
  stretching across the whole screen. Album grids and song lists still use all of it.

### Fixed
- With a locked system keyring that shows no unlock prompt, the app could take nine seconds to open (three
  waits of three seconds). It now waits once.
- Saving genres found online skips an album you've given a genre in the meantime: yours stays.
- Tests can't reach the internet by accident.

## [0.9.9.6] - 2026-10-17

Saving genres for many albums at once works properly: fast, with progress, and without endless rescans.

### Fixed
- Saving genres for a few hundred albums ("Find all online") seemed not to work. Every song was copied whole
  to write its tag, so it took a very long time, in the background with nothing to show for it. Meanwhile
  the library rescanned over and over, and finding again turned up the same albums. Now:
  - When the new tags fit in the room a file keeps for them (the usual case), only that room is rewritten,
    with no copy. A file that has to grow is still written in a copy that then replaces it.
  - Library health shows "Saving genres to your files: 34 of 221 albums", with Stop, and the count of
    albums without a genre goes down as it goes. Find all waits until the saving is done.
  - One album that can't be written no longer stops the rest.
  - Hallucinate's own tag saves no longer set off a library rescan.
- ReplayGain measuring gives a song longer before counting it as unreadable, so a busy disk doesn't make
  songs fail.

## [0.9.9.5] - 2026-10-17

A fix for the window freezing while ReplayGain measured, visualizers that run on every graphics driver, and
narrow windows where nothing runs off the edge.

### Fixed
- The window could stop responding while ReplayGain measured your music (the crash report from 0.9.9.3
  showed it waiting forever on a song the decoder had choked on). Songs are now decoded for their waveform
  and loudness in a separate helper process: if it gets stuck on a file, or crashes, it's ended, that song is
  passed over, and the next one gets a fresh helper. The window never waits on it.
- In a narrow window, or with the queue open, nothing runs off the right edge any more:
  - Settings: long options wrap, and rows of fields and buttons wrap onto a second line (the update
    check, Check now and Cancel among them). The equalizer fits.
  - The Songs filters, the Recap header and an artist's buttons wrap too.
  - The sidebar folds to icons when there isn't room for it and a page beside it, and the queue and lyrics
    panels narrow in a small window.
  - The random album card on Home makes room.
  - In the player bar, the track's format, stars and signal path no longer run into the time and waveform:
    what doesn't fit beside the cover is left out, and the play controls move aside rather than over the
    track. In a window under about 740 pixels, the volume slider, lyrics and radio buttons step out of the
    bar (the mouse wheel over the bar sets the volume then; radio is in Ctrl+K).
- The Aurora, Halo and Waves visualizers drew nothing on some graphics drivers. They no longer use the
  shader feature those drivers can't run, and a style that still can't run shows the bars instead (with the
  reason in Copy debug info) rather than an empty page.
- The visualizers glow for a black or colourless cover too, instead of staying almost dark.

### Added
- Shrimp Boat (PPG's soft peach, #F5BE9D) as an accent colour.

## [0.9.9.4] - 2026-10-17

Music servers, your choices saved into the files, and a fix for the window freezing while left idle.

### Added
- Music servers: songs on your Jellyfin server, or your Navidrome, Gonic, Airsonic or other Subsonic server,
  join your library and play like your own files, in albums, artists, search, playlists, smart playlists, stats and history. Switch
  it on in Settings → Features, then add a server in Settings → Music servers.
  - Your sign-in is kept in your system keyring. For Subsonic it's the password, which is never sent: each
    request carries a one-time code. For Jellyfin it's only the access token the server gives; the password
    isn't kept, and removing the server signs it out there.
  - The app warns about a link that isn't secure and isn't on your home network.
  - Each server's albums are its own, so they don't merge with copies you have as files, and duplicate
    checks keep your own file.
  - A sync adds, updates and takes out songs to match the server, keeps songs you removed out, and fetches
    each album's cover once.
  - Songs from a server that can't be reached, or while offline mode is on, are skipped. The server is tried
    again every few minutes.
  - Plays count on the server too.
  - Server songs can't be put in the trash, and their tags are edited on the server.
- Star ratings are saved in the songs' own tags too, so other players (foobar2000, MusicBee, Strawberry,
  Windows) see them. On by default; switch it off in Settings → Library.
- A cover you add is also saved as cover.jpg in the album's folder (not in a folder shared with other
  albums, where it would become all of theirs). "Also embed in the audio files" is remembered, and both are
  in Settings → Library.
- MP4 and WMA ratings from other players are read too.

### Fixed
- The window could stop responding while sitting idle with a radio station restored from last time. A
  station was connected (paused) at start; when the station dropped that idle connection, Hallucinate
  reconnected over and over in the background, and a reconnect that got stuck looking up the station's
  address froze the window. Now:
  - A station is connected only while you listen. Restored at start, it's only shown, and pausing hangs up
    (live radio can't be paused). Play connects again, to what's on now.
  - Nothing reconnects in the background while you're not listening.
  - Before any stream is handed to the player (a station, a podcast stream, a music server's song), its
    server's address is looked up in the background, so a slow or broken lookup can't freeze the window.
    One that fails says "Couldn't find the station" instead.
  - A stream that's still opening when you pause, stop or switch is set aside to finish on its own, instead
    of the window waiting for it.
  - Sound devices appearing or going away while nothing plays (a headset sleeping, a monitor's speakers)
    are picked up when you press play, instead of reopening the player each time.
- A system keyring that's locked or slow to answer no longer holds up the window at start: Last.fm and
  ListenBrainz say "Waiting for the system keyring to unlock…" and sign in once it answers.
- A library scan that's slow reading a file (a network share, a drive waking up) no longer keeps the
  library locked while it waits, so the rest of the app carries on.
- A song on a disk that's waking up, or on a network share that has gone away, no longer freezes the window:
  - Playing it shows "Opening…" and starts once the disk answers, or says the file didn't open.
  - Switching away from a song that's still opening doesn't wait for it.
  - Waveforms and ReplayGain measuring open each file in the background first.
  - Quitting doesn't leave the app running in the background, waiting on a file or stream that won't open.
- Saving or removing a Last.fm or ListenBrainz sign-in can't hang the window on a keyring that doesn't
  answer, and neither can moving sign-ins over from an old version at start.
- Checking podcasts for new episodes is lighter: only episodes the feed changed are written, and the lists
  refresh once after every show is checked instead of after each one.
- Last.fm and ListenBrainz errors are in plain words ("Couldn't reach Last.fm: the server is having trouble;
  try again later" rather than "HTTP Error 500: Internal Server Error"), and their requests carry the real
  version.
- What you choose stays chosen:
  - A cover you picked is no longer replaced by the songs' own picture when the files are read again.
  - A rating you cleared no longer comes back from the file's tags at the next scan.
  - Lyrics of your own (embedded, or an .lrc beside the song) now win over lyrics found online earlier.
- Nothing is looked up again for no reason:
  - When LRCLIB has no lyrics for a song, that's remembered for a month instead of asked again every play.
  - Saving tags or a rating into a song no longer makes the app measure its loudness or draw its waveform
    again (the audio is the same).
- A rating of one star written as RATING=1 (foobar2000) was read as five stars.
- Clearing a field in a WMA file's tags failed to save.
- The cover saved for an album is written whole or not at all, and the one it replaces is removed instead of
  piling up.
- Two saves of the same song at once (a tag edit and a rating) can't undo each other.
- A full rescan no longer waits on album and artist pages kept underneath for Back: they catch up when you
  go back to them.
- A CUE sheet whose last song starts past the end of its file is no longer read again on every library scan.
- A star rating or like you just set no longer flips back for a moment when the lists refresh.
- Without a private runtime folder (some X sessions, ssh), the control socket lives in a folder of its own
  that other users can't use, instead of a shared name another user could take first.
- On Windows, the control connection's name has a random part kept in your own app-data folder, so another
  account on the same PC can't take it first and stop Hallucinate starting.
- Debug info and crash reports now leave out song files, music folders and links, as well as the home
  folder. Log lines no longer name the album or station they're about.

### Changed
- Finding lyrics online (LRCLIB) has its own switch in Settings → Internet & sharing.
- Playing a station from the Radio Browser directory no longer tells Radio Browser you played it.
- The README has a Privacy section: what goes online, when, and what's sent.
- Release builds install exact versions of every package, checked against their checksums, and a fixed
  release of appimagetool, also checked: a build gets the same files every time.

## [0.9.9.3] - 2026-10-17

Hardening on the way to 1.0, plus a few things asked for while testing.

### Added
- Rearrange the sidebar: drag an entry up or down, right-click it for Move up and Move down, press Alt+Up or
  Alt+Down on it, or use the list in Settings → Features (with Reset).
- Find genres online. In Edit album (or Edit tags), **Find online** next to Genre asks MusicBrainz and offers
  its other suggestions to pick from. In Library health, each album without a genre has **Find genre**, and
  **Find all online** looks them all up, then shows what it found to tick, change or pick another before
  anything is written. Genres come from the album where MusicBrainz has one, else from the artist (those start
  unticked).
- Heard on the radio: the Internet radio page lists every song a station played while you listened for a
  minute or more, by day, with search, Find in your library, Copy and Remove.
- Your listening on the Internet radio and Podcasts pages: hours this week, this month or all time, songs heard
  or episodes finished, and your top stations or shows. Kept apart from the music's stats.
- Podcast episodes can count on Last.fm and ListenBrainz, as the show and the episode's title (Settings →
  Internet & sharing; off unless you turn it on).
- Backups include the radio log and listening time.
- A song heard on the radio that's also in your library is scrobbled with your copy's album.
- If the window stops responding for 20 seconds, what Hallucinate was doing is recorded, and the next start
  offers it as a report to copy (like a crash report), with what the window and player were doing just
  before. A computer going to sleep doesn't count.

### Changed
- Switching off Liked Songs also hides the heart buttons, the menu item and the Last.fm loves options. A test
  now checks every page with each feature switched off.
- Search everywhere and the Podcasts page stay quick with tens of thousands of episodes.

### Fixed
- Songs scrobbled from internet radio no longer have the station's name as their album: they're the song and
  its artist (and its album, if it's in your library).
- The fields in Edit album and Edit tags have names for screen readers.
- A station that goes silent without closing the connection is noticed after 15 seconds and reconnected
  (it used to look like it was still playing, forever).
- Reconnecting to a station that dropped now really opens a new connection (it could carry on waiting on the
  old one).
- A full code review for bugs and safety. Among the fixes:
  - Links from stations, podcast feeds and online lookups must be web links (http or https), redirects
    included, and saved passwords are never sent on to another site.
  - Files and settings are written whole or not at all, so a crash or full disk can't leave half a file.
    Your data folders are private to your account.
  - An update is checked against its published checksum again just before it's installed.
  - Backups are checked before restoring.
  - A tag edit can't damage a song if saving fails.
  - Several dialogs no longer accept an empty name or a link that isn't a web link.
  - Space and Enter on a focused button press that button instead of play/pause.
  - Radio stations and podcast episodes can't be given star ratings.
  - Back and Forward skip a playlist or show you've deleted.
  - Long playlist names and artist lists are shortened instead of running off the page.
  - The queue's Clear button is greyed out when the queue is empty, and Enter saves in Edit tags.

## [0.9.9.2] - 2026-10-16

Polish everywhere, podcasts done properly, and your own touches on the look.

### Added
- Ribbon, a new theme in deep red.
- Two new visualizer styles: Halo (a ring of light that swells with the spectrum and sends out ripples on the beat) and Waves (layered waves of light whose heights follow the music).
- Pick an accent colour of your own for any theme (it's kept readable), follow the system's light or dark mode with a theme for each, or make your own theme from the current one (Settings → Appearance).
- Reduce motion (Settings → Appearance): no page transitions, zooms, spinning record, growing buttons or drifting backdrop.
- A show's page glows in its cover's colours, like an album's.
- Podcasts have their own section in Settings: how far skip back and forward go (the buttons show it), how often feeds are checked (or only when you ask), whether the show's next episode follows or playback stops, how close to the end counts as played, how many episodes a newly followed show downloads, and which downloads to keep (until played, the newest few per show, or until you remove them), with the space they take and a button to remove them all.
- Show settings on each show's page: newest or oldest first, hide played episodes, a speed of its own (change the speed while it plays and the show remembers it), skip its intro or outro, and how many of its newest episodes download by themselves.
- Find an episode within a show, and read an episode's show notes from its menu.
- Undo on the toasts that follow removing songs from the library, clearing the queue or taking a song out of it, removing a station, and marking a whole show played.
- Click the playing song's cover or title to go to it: its album, the station's page or the episode's show. The queue opens scrolled to what's playing.
- Song and episode lists work from the keyboard: Up and Down (and Page Up/Down, Home, End) move between rows without changing the volume, Enter plays, and the Menu key or Shift+F10 opens the row's menu.
- Up next for podcasts: line up episodes from any show and they play in that order, from Podcasts or an episode's menu.
- A notification when a show you follow has new episodes (Settings → Podcasts; on by default).
- Search finds your stations, shows and episodes too, alongside music.
- Pages remember how far down you'd scrolled when you come back to them with Back or from the sidebar.
- The mini player works with radio (it says LIVE, with no seek bar) and podcasts (skip back and forward buttons).
- The first-run welcome mentions internet radio and podcasts, with a switch for each.
- After an update, a short card says what's new. It shows once, and never on a first start.
- Back up and restore (Settings → Library): likes, ratings, playlists, play counts, listening history, music folders, stations and podcasts in one file. Restoring merges into what you have; nothing is deleted.
- An equalizer for each output device, if you want one (in the equalizer): headphones and speakers keep their own settings and switch over by themselves.
- Liked Songs and Last.fm loves stay in step if you choose to (Settings → Internet & sharing): liking a song loves it on Last.fm, and your existing loves can be brought in as likes.
- Smart playlist rules for lossless, sample rate and date liked.
- ReplayGain can be measured by itself for new music after each scan (Settings → Playback).
- The album tag editor can look the album up on MusicBrainz and fill in its title, album artist, year, genre and, if you want, every track's title and number.

### Fixed
- Renaming a playlist from the sidebar updates its page's heading straight away.
- Buttons that can't be pressed right now look it (dimmed), so "Saved" and "Following" no longer look like buttons to press.
- A station that stops answering says so in plain words instead of showing Qt's error text.
- Feeds, stations, MusicBrainz and cover lookups that fail say why in plain words ("the server couldn't be found", "nothing was found at that link") instead of showing Python's error text.
- In a narrow window, History says when its heatmap is showing only the last few weeks.

## [0.9.9.1] - 2026-10-16

Turn off what you don't use, and turn on internet radio and podcasts if you want them.

### Added
- Settings → Features: switch off what you don't use (Liked Songs, Folders, Stats, History, Recap, Visualizer, Library health, lyrics, and each card on Home). It disappears everywhere: the sidebar, Ctrl+K, links and shortcuts. Switch it back on and everything is still there.
- Internet radio (off until you switch it on in Settings → Features). Save stations by their stream link (.pls and .m3u links work too), import or export them as playlist files, or find them in the Radio Browser directory. The song a station is playing shows as the artist and title everywhere, including the tray, media keys and Discord. Dropped streams reconnect by themselves. Radio never counts toward your stats, history or recap; songs heard on the radio can count on Last.fm and ListenBrainz if you choose to (Settings → Internet & sharing). Offline mode stops it all.
- Podcasts (off until you switch them on in Settings → Features). Follow shows by their feed link, find them in the Apple Podcasts directory, bring your list from another app (OPML import and export), or add a folder of episode files. Episodes pick up where you stopped, show how much is left, and are marked played when you finish them; Podcasts shows what you were listening to and what's new. Download episodes to listen offline, by hand or automatically for a show, and have them removed once played. Chapters, skip back 15 s and forward 30 s, and a playback speed of their own (up to 3×) that doesn't change the music's. Episodes never count toward your stats, history or recap.

### Fixed
- The right-click menu in text fields uses the app's theme (it was a native menu with a white highlight that was hard to read).

## [0.9.9] - 2026-10-16

Right-click menus everywhere, back and forward like a browser, and fixes for narrow windows.

### Added
- Right-click works on everything you'd expect: songs everywhere (lists, queue, history, the playing song, Now Playing's cover), artists, folders, playlists in the sidebar, top artists and albums on Stats, and the random album on Home. The menus match the rest of the app.
- Songs can be removed from the library or moved to the trash, one at a time or as a selection ("More…" on the selection bar). The song menu also has Go to album, Go to artist, Show in folder, and Remove from the queue.
- Library health: every listed item opens its usual menu on right-click or long press, and clicking it opens the album or plays the song. Duplicates gets "Keep the best copies", which hides every copy but the best one of each song (lossless first, then bitrate and sample rate). Nothing is deleted.
- Back and forward like a browser: the mouse's back and forward buttons, plus Alt+← and Alt+→, step through the pages you've visited, across sections too.

### Fixed
- Home at narrow window sizes: the format breakdown no longer spills out of its card (the four facts go two by two when space is short), and this month's top artists stay inside the Listening card.
- The 12-month heatmap on History shows the most recent weeks that fit instead of running past its card in a narrow window.
- Letters on covers without art (artist avatars, Library health rows) are readable in every theme.

## [0.9.8] - 2026-10-13

Getting ready for testers: crashes leave a report, downloads are less than half the size, and the app starts
faster, uses less power while it waits and works better with screen readers.

### Added
- If Hallucinate crashes or runs into an error it can't handle, the next start offers a report to copy into a bug report: what went wrong, with the same setup details as Copy debug info. It never includes file paths, names or anything from your library.

### Changed
- Much smaller downloads: the AppImage is 108 MB instead of 270 MB, the macOS app 66 MB instead of 179 MB, and the Windows downloads less than half their size. They used to carry all of Qt, including a web browser engine Hallucinate never uses. Every build is now checked to play MP3, AAC, ALAC, FLAC, Ogg, Opus and WAV before release.
- Faster start: with a big library the window opens in under a second on later starts (the full database check now runs only after a crash, or weekly).
- Less power while idle: the backdrop drifts at a gentler frame rate, the seek bar stops redrawing the window ten times a second while another window has the focus, and a paused Now Playing stops drawing altogether instead of running the visualizer.
- Screen readers: every button, link, card, slider and field now has a spoken name and role, including the main Play/Pause button, album tiles, links on artist and album names, the listening heatmaps and the equalizer bands. Icon buttons say what they do ("Previous track") and toggles say whether they're on.

## [0.9.7.1] - 2026-10-13

### Changed
- New icons in place of the four-point sparkle, each saying what it's for: a calendar with a small chart for Recap, a list with a filter for smart playlists, a pulse line for Library health, overlapping pages for duplicates, and a download arrow for an available update.
- Screenshots and the tour clip show the new icons.

## [0.9.7] - 2026-10-13

### Fixed
- Album covers and artist pictures had jagged, stair-stepped rounded corners, and small round pictures (such as the top artists on Home and Stats) came out as octagons. Their edges are now smooth at every size.
- The update check reads four-part version numbers (such as 1.2.3.4), in case a release ever uses one.

### Changed
- The tour clip at the top of the README is sharp again; it had turned blocky from being compressed twice.
- A new social preview showing the app as it looks now, and the website and README brought up to date.

## [0.9.6] - 2026-10-13

A polish release: menus, dialogs and empty pages now look like the rest of Hallucinate.

### Changed
- Menus, dialogs, dropdowns, tooltips and text fields share the app's look: glass panels with soft shadows, rounded corners, the display font for dialog titles, pill buttons (the confirming one in the accent colour) and a short fade as they open. The page behind a dialog dims.
- Menu items have icons, and "Remove from library" and "Move to trash" are in the warning colour.
- Confirmations name their action ("Move to trash", "Remove", "Update now") instead of a bare "OK", and the trash confirmation's button is red.
- Pages with nothing to show explain what to do, with a button where there's an obvious next step: Songs, Albums and Artists before any music is added ("Open Settings"), Liked Songs and empty playlists, smart playlists with no matches ("Edit rules"), the queue, Search, Folders and History.
- New screenshots throughout, and a looping tour of the app at the top of the README and the website.

### Added
- Deleting a playlist or smart playlist asks first.

### Fixed
- The menu item under the pointer was white on white in dark themes, so it couldn't be read. It's now tinted with the theme's accent and stays readable in every theme.
- With "Show track info" on, artist pages and Recap drew an empty dark pill after each song in their lists. They now show the song's format, or nothing when it isn't known.
- Dropdowns cut their text short ("All ye…"), and the queue panel's buttons ran into its title when the panel was narrow.

## [0.9.5] - 2026-10-12

### Added
- Hallucinate has its own Flatpak repository: install it from the website (or with `flatpak install --user https://phosphene-dev.github.io/Hallucinate/hallucinate.flatpakref`) and it updates with your other Flatpak apps, through your software centre or `flatpak update`. Updates download only what changed. Every release also has a single-file `.flatpak` bundle that sets up the same repository. Everything is signed with the project's key. Hallucinate won't be submitted to Flathub; the runtime still comes from there.

### Changed
- Settings no longer says updates come "through Flathub": in the Flatpak and in distribution packages, they come through your software centre or package manager.
- The Flathub submission helper (`scripts/flathub_manifest.py`) is gone.

## [0.9.4] - 2026-10-12

Big libraries: Hallucinate is now tested with a quarter of a million songs (and a 300,000-listen history), and stays smooth at that size.

### Improved
- Faster with large libraries. On a 250,000-song test library: ready 8.7 → 5.5 s after start-up, a rescan or tag edit applies in 6.7 s instead of 12.7, and memory use is a third lower (1.5 → 1.1 GB).
- No more stalls on big libraries: opening Albums (half a second → under 0.1), the timeline (a third of a second → under 0.1) and applying a rescan (two-thirds of a second → a quarter or less) no longer hold the window up. A rescan that changes nothing no longer redraws anything.
- The timeline shows two rows of each year with "Show all" for the rest, so a year with hundreds of albums doesn't make you scroll past it.
- Search's album and artist results, smart playlists, radio and Home's mix no longer slow down as a library grows.
- An album's page opens without scanning the whole listening history.

## [0.9.3] - 2026-10-12

A safety and stability release: nothing looks different, but more can go wrong without hurting you.

### Security
- Song titles, lyrics and online lookup results can no longer format the interface or make it go online. A tag containing an image link used to make the window fetch it (a tracking pixel that also slipped past offline mode). All text is now shown as plain text, and the interface refuses any request that isn't local.
- Answers from online services are capped in size, so a broken or hostile server can't fill memory.
- The update check keeps only the version number from a release and only opens this project's own release page.
- The control socket (`hallucinate --next` and friends) now lives in your private runtime folder, so another user on the same computer can't block Hallucinate from starting.
- Dependencies are checked against known vulnerabilities in CI (none today).

### Stability
- The library database (likes, plays, playlists, history) is backed up once a day, keeping five. If it's ever damaged (a crash mid-write, a failing disk), it's set aside and the newest backup restored automatically, with a message saying so; nothing is deleted.
- A memory leak is fixed: each library reload (after a rescan, a tag edit or a folder change) left the previous album and artist song lists in memory for the rest of the session. The cache of visited pages is also capped.
- The cover thumbnail (512 MB) and waveform (256 MB) caches are kept to a size limit, dropping the least recently used.
- A damaged iTunes/MusicBee library file now gives a clear "this file looks damaged" message when importing.
- Malformed audio files, CUE sheets, playlists, lyrics, library imports, themes and Hallucinate's own state files are now fuzz-tested.
- Long-running checks on a 12,000-song library (every page, search, theme changes, rescans, queue changes) show memory levelling off with no further growth.

## [0.9.2] - 2026-10-12

### Added
- Album menus: right-click an album (or its "…" button, or the "…" on its page) to play it, play it next, queue it, add it to a playlist, edit its info, go to the artist, remove it from the library or move it to the trash. Works on the album grid, the colour wall, the timeline, Home, Search, Stats and artist pages.
- Select several albums with Ctrl/Shift+click in the album grid, the colour wall or search; a bar then plays, queues, adds to a playlist, removes or trashes them all. Right-clicking a selected album acts on the whole selection.
- Remove from library: the files stay on disk and rescans leave them out; Settings → Library brings them back. Plays, likes and playlists are kept.
- Move to trash: the music files go to the system trash (recoverable there), and a folder left with only covers or logs goes too. Nothing is ever deleted outright, and library folders themselves are never trashed.

### Fixed
- "Find cover online" no longer stops at "Network error: HTTP Error 500" when the Cover Art Archive (archive.org) fails one image: it tries a smaller size, the next matching release and the album's release-group cover, retries MusicBrainz once if it's busy, and says plainly when the servers are having trouble.

## [0.9.1] - 2026-10-12

### Fixed
- Typing a search in a big library no longer freezes the window. Results came over one value at a time, and each value had to wait for any background work in Python (a rescan, cover thumbnails, the equalizer), so a page of results could stall for most of a second on every keystroke. They now come over as one list, and song rows look up likes, the playing song and the format setting once per page instead of once per row (every song list benefits).
- Searches typed slowly no longer queue up behind each other: a search that's already been overtaken by more typing is skipped, so the latest results arrive straight away.

## [0.9.0] - 2026-10-12

### Added
- Offline mode (Settings → Internet & sharing): Hallucinate makes no internet connections at all. Lyrics and cover lookups, Last.fm and ListenBrainz, headphone EQ downloads and update checks stay off, and Discord status shows no cover art. Scrobbles wait in their queues and are sent when it's turned off; nothing is remembered as "not found" because of it. Every request goes through one place in the code, and a test fails if new code connects any other way.
- Update now: with the update check on, the Windows installer build and the AppImage can install a new release themselves. The download is checked against the SHA-256 digest GitHub publishes for it, then the installer runs silently (Windows) or the AppImage is swapped in place, and Hallucinate reopens on the new version.

### Changed
- "Scrobbling & sharing" in Settings is now "Internet & sharing".
- Closing the window now asks whether to quit, minimize or keep playing in the tray, with "Remember my choice"; Settings → Desktop → "When I close the window" changes it later. Minimize isn't offered on tiling window managers that have none (Hyprland, Sway, i3 and others). Anyone who had "Keep playing in the tray" on keeps it.
- Copies installed by a system package manager (AUR and other distribution packages) no longer offer the update check; the package manager updates them.

## [0.8.2] - 2026-10-12

### Fixed
- The Recap card's glows no longer square off its rounded corners; they now follow the card's shape, in the app and in saved images.

## [0.8.1] - 2026-10-12

### Changed
- Hallucinate now lives at https://github.com/Phosphene-dev/Hallucinate and its website at https://phosphene-dev.github.io/Hallucinate/. Old links redirect for now. The update check, "Report a bug" and the lyrics lookup's user agent point to the new address.
- The app ID is now `io.github.phosphene_dev.Hallucinate` (Flatpak, macOS bundle and Windows taskbar), ready for Flathub.

## [0.8.0] - 2026-10-12

### Added
- Select several songs at once: Ctrl+click toggles a song and Shift+click selects a range in any song list (songs, albums, artists, playlists, smart playlists, folders, search, stats, recap). A bar above the player then plays them, plays them next, queues them, adds them to a playlist (or a new one), likes or unlikes them, rates them or edits their tags together; fields that differ between them are marked mixed and left alone. Esc or leaving the page clears the selection.
- Undo queue changes (Ctrl+Z, or Undo in the queue panel, 20 steps): clearing the queue, removing or moving a song, or replacing the queue by playing something else. The playing song carries on when it can.
- Skip tracking: moving on by hand from a playing song before it counts as a play records a skip. Smart playlists get a Skip count field, and radio plays songs you keep skipping less (unless they're liked).
- Import from other players (Settings → Library): play counts, skips, last played, ratings and playlists from Strawberry, Clementine, Rhythmbox, MusicBee and iTunes/Apple Music, and foobar2000 play counts written to tags. Libraries in their usual places are found for you; importing again never counts twice, and ratings set here are kept.
- Find every missing cover at once from Library health (MusicBrainz and the Cover Art Archive, paced to MusicBrainz's one request a second, with progress and Stop).
- Headphone crossfeed (Settings → Sound): Light, Medium or Strong, so hard-panned stereo is easier on headphones. Shown in the signal path.
- Lyrics timing: nudge synced lyrics 0.25 s earlier or later in the lyrics panel or Now Playing, and save the corrected timing as an .lrc file next to the song. LRC [offset:] tags are honoured.
- CUE sheets stored inside the audio file (a CUESHEET tag in FLAC, Ogg, WavPack or Monkey's Audio, or FLAC's native cuesheet block) split it into songs, and CUE songs now get their own waveform seek bar.
- Copy debug info (Settings → About): versions, system, display and scaling, audio output, playback settings and the recent log for bug reports, with the home folder redacted and no file paths or account names. A Report a bug link sits next to it.
- An optional update check, off by default: when turned on it asks GitHub for the latest release at most once a day and shows "Update to …" in the sidebar when a newer version is out. It's off inside the Flatpak, where Flathub delivers updates.
- `scripts/flathub_manifest.py` writes the Flathub submission manifest for a release tag.

### Changed
- Settings are grouped into Appearance, Playback, Sound, Library, Scrobbling & sharing, Desktop and About, with chips to jump to each and a search box that keeps only the sections matching what you type.
- Small and tiled windows: the player bar sizes its controls to fit (no more overlap with the seek bar in narrow windows; the mini player button hides below 1100 px, Ctrl+M still works), and the selection bar sits over the page with short labels when space is tight.
- Every page, the queue, Now Playing and the welcome are now tested in all 17 themes for warnings and unthemed white areas.

## [0.7.0] - 2026-10-12

### Added
- Pride themes: Pride, Trans Pride (dark and light), Bi Pride, Lesbian Pride, Nonbinary Pride, Pan Pride and Ace Pride. Each is a calm, readable theme built around its flag: the flag's colours drift through the backdrop (very bright stripes are softened, and black, white and grey stripes stay out of it), a slim flag stripe sits under the logo, and the accent comes from the flag. Every text and accent colour meets WCAG AA contrast. Themes can now carry a `palette` of their own colours.
- The welcome's theme picker scrolls and shows each flag on its tile.

## [0.6.1] - 2026-10-12

### Fixed
- The Stats page's top artists and top albums showed as white rows with unreadable text.
- The sidebar no longer piles its entries on top of each other in short windows (tiling window managers, fractional scaling): entries tighten up, and whatever still doesn't fit scrolls above Settings.
- An accent taken from a dark album cover (Settings → Appearance → album colours) could make the playing song's title nearly invisible; it is now lightened (or darkened on light themes) until it reads.

## [0.6.0] - 2026-10-11

### Added
- Artist pages: a round picture lit by its own colours, facts (albums, songs, hours, years active, genres), your listening (plays, time, rank among your artists, first listen, plays per month for the last year), most played songs, the discography grouped by year, albums they appear on, and every song on demand. Radio starts from their most played song.
- Recap (in the sidebar): a week, month or year of listening summed up, with listening time against the period before, plays, songs, artists and days, top artists, albums and songs, new artists, top genres, the busiest day, the longest streak, when you listen (time of day, day of the week, and month by month for a year) and albums added. Step back through earlier periods, and save the highlights card as an image in Pictures.
- ReplayGain analysis: songs whose files have no ReplayGain tags can be measured (EBU R128 / ITU-R BS.1770 loudness, ReplayGain 2.0's -18 LUFS reference), with album gain from each album measured as a whole. Start it from Settings → Playback or from the new "Songs without ReplayGain" check on the Library health page. Files are never changed: results are kept in the library, survive rescans while the file is unchanged, and tags always win. The signal path marks measured gain.
- Headphone correction: search AutoEQ's 8,800+ headphone profiles in Settings → Equalizer (or import a ParametricEQ / GraphicEQ file) and the equalizer corrects your headphones towards neutral, under your own band settings, with headroom so it can't clip. The signal path names the profile.
- Lyrics in Now Playing: the lyrics button (or L) shows synced lyrics karaoke-style beside the cover, the sung line large and the others fading; click a line to jump there. Unsynced lyrics scroll.
- Playlist files: import M3U, M3U8 and PLS playlists (Playlists → + → Import; songs are matched by path, then by artist and title, then by file name, so playlists from another computer still work) and export any playlist, smart playlist, Liked Songs or the queue as M3U8, with relative paths when the songs sit below the playlist's folder.
- Star ratings: rate songs one to five stars from the track menu, the player or Now Playing (Ctrl+1…5, Ctrl+0 clears; clicking the same rating again clears it). Ratings written by other players (POPM, RATING, FMPS_RATING) are picked up until you rate a song here, and smart playlists can use them ("Rating is at least 4", sort by rating).
- Folder view (in the sidebar): browse the library by its folders on disk, with breadcrumbs, subfolders showing their song count, length and a cover, and the songs in each folder. Play, shuffle or queue a folder and everything below it.
- CUE sheets: a single-file album with a .cue sheet (one big FLAC, APE, WavPack or WAV) appears as its separate songs, with titles, performers, album, year, genre and ReplayGain from the sheet. The songs play gaplessly as one piece, and likes, ratings, history and playlists work as for any other song. Sheets that name the WAV a rip was made from still find the encoded file. Tag editing is turned off for these songs (edit the .cue instead).
- A first-run welcome: a fresh install opens on choosing your music folders (with a live count of songs found), a theme (from live previews) and, optionally, ListenBrainz or Last.fm scrobbling, instead of an empty Home. It can be skipped, and everything can be changed later in Settings.
- `scripts/bench_library.py` times the heavy library queries against a synthetic 50,000-song library.

### Changed
- Faster with big libraries (measured on 50,000 songs and 200,000 listens): artist pages 660 → 13 ms, "On this day" 950 → 85 ms, the colour wall's first run 4.2 → 1 s, history totals 2 → 0.5 s. The play log keeps accent-folded copies of artist, title and album (added once on upgrade).

## [0.5.0] - 2026-10-11

### Changed
- A new look of its own, inspired by the logo: a slowly drifting, cover-tinted backdrop with fine film grain; frosted glass panels; a floating player; a navigation rail that collapses to icons (playlists move into a menu); and the Unbounded display typeface (SIL OFL, bundled) for headings. Album covers lift and glow on hover, and pages dissolve in. The background motion can be turned off in Settings → Appearance. Everything is drawn with gradients, so it also works without a GPU.

### Added
- A waveform seek bar: each track's loudness is drawn as bars in the player (the played part lit, the time under the pointer on hover, click or drag to seek). Tracks are analysed once in the background, the next one ahead of time, and cached on disk.
- Home is now about your own library instead of a feed: a random album to play (or roll again), a 26-week listening heatmap with your streak and this month's top artists, library facts (hours of music, size on disk, lossless share, formats), a "Rediscover" shelf of albums you haven't played in three months (or ever), "On this day" from past years, and recently added albums. Recently played and your mix move to the Stats page, next to its top tracks.
- Signal path: a pill in the player says whether the sound reaches the output untouched; click it for every stage from file to device (source format, ReplayGain, equalizer, speed, volume, crossfade, output device and its rate), with the ones that change the sound lit, including resampling when the device runs at another rate.
- Library health (Settings → Library, or the link on Home): a score and checks for missing library folders, songs missing artist or album tags, albums split in two by mixed album-artist tags, albums without a cover, track numbers, a year or a genre, probable duplicates and low-bitrate files, each with a fix next to it (find a cover, edit tags or the album, remove a folder).
- Command palette (Ctrl+K): jump to any page, run any command (playback, views, visualizer style, theme, new playlist, rescan…) or open an album, artist or song by typing a few letters.
- Album pages are now sleeves: the cover large and lit by its own colours, liner notes (genre, format and sample rate, discs, size, when it was added, your plays with first and last listen, liked songs) and tracks split by disc. Play starts the album in order.
- The Albums page has three views, remembered between visits: A–Z, a colour wall (covers edge to edge, ordered round the colour wheel, then greys; colours are measured once per cover and cached) and a timeline (decades, then each year with its albums).
- Now Playing: press F, or the new button in the player, for a full-window view with the visualizer as a living backdrop in the cover's colours, a large cover, the track, a waveform seek bar and the controls. It melts in, the controls and pointer fade away when the mouse rests, Esc closes it, and F11 makes it full screen. Vinyl mode slides the record out of its sleeve and spins it while the music plays.
- New visualizer styles drawn with GPU shaders and tinted by the current cover: Liquid (flowing ink), Aurora (curtains of light that rise with the spectrum) and Nebula (a turning cloud of gas and stars that breathes with the bass), plus the bars. The Visualizer page now fills the page. The shader styles need hardware graphics; with Qt's software renderer the bars are shown instead.
- A History page with every listen, newest first and grouped by day (with each day's plays and listening time). Search it, narrow it to today, 7 or 30 days, this month or this year, pick a day on the 12-month heatmap, filter by artist (click an artist's name) or by source (played here or imported from Last.fm/ListenBrainz), play a song again, or remove a listen that shouldn't count (its song's play count follows). Clicking a day on Home's heatmap opens it here. The queries behind it are built to drive weekly, monthly and yearly summaries later.
- Project website at https://phosphene-dev.github.io/Hallucinate/ (GitHub Pages), styled after the logo. It detects the visitor's OS for the download button, and is rebuilt automatically after every release and whenever the site, screenshots or changelog change.

## [0.4.0] - 2026-10-10

### Added
- Windows media controls (System Media Transport Controls): media keys, the volume/media overlay and the lock screen show the current track with artwork and timeline, and can play/pause, stop, skip, seek, and toggle shuffle and repeat. CI tests them against the real Windows API on a Windows runner; the Windows build bundles the WinRT bindings.
- Smart playlists: live rule-based playlists (title, artist, album, album artist, genre, format, path, year, length, bitrate, play count, date added, last played, liked; match all/any; sort; limit), listed under Playlists and re-evaluated as the library, likes and plays change. The rule editor previews the description and the number of matching songs. Rules are validated and compiled to parameterized SQL.
- Radio mode follows a smart playlist's rules when it continues one.
- Radio mode: when the queue is about to end, similar tracks from the local library are appended so playback continues gaplessly. Tracks are scored on listening-session co-plays with the recent tracks, shared and co-played artists, genre, year, likes and play counts, with recently played tracks held back and artists varied. Toggle it with the radio button in the now-playing bar.
- Output device picker in Settings → Playback. The choice persists; while the chosen device is unplugged, playback uses the system default and switches back when it returns. The equalizer follows the chosen device.
- Save the queue as a playlist from the queue panel.
- Drag audio files or folders onto the window to play them, or onto the queue panel to append them. Folders play in directory, disc and track order; files outside the library are read from their tags.

### Fixed
- On Python 3.10 and 3.11, PySide6 6.12.0 drops a reference to `True` on every signal emit, which eventually crashes the interpreter (CI caught it as a crash at exit). Those Pythons now stay on PySide6 6.11; Python 3.12+ is unaffected, as are the AppImage, Windows, macOS, Flatpak and AUR builds. A test guards against affected combinations.

## [0.3.3] - 2026-10-10

### Fixed
- Gapless playback no longer cuts off the end of each track: tracks play to their last sample and the next track starts just in time to join without a gap (within a few milliseconds in tests). The last track of a queue also plays to the end.

### Changed
- CI tests Python 3.10 through 3.14, checks that audio decodes inside the Flatpak, and requires the Flathub linter to pass.

## [0.3.2] - 2026-10-10

### Fixed
- The app could freeze permanently when changing track right after seeking (a deadlock between Qt's FFmpeg audio thread and Python); audio outputs are now created on the C++ side.
- In Flatpak, the window and MPRIS desktop entry now match the installed `.desktop` file, so desktops show the right icon.
- Intermittent CI segfaults and MPRIS test failures; tests now fail if they leave Qt objects in reference cycles.

### Changed
- Flatpak manifest is Flathub-ready: KDE 6.11 runtime with the PySide BaseApp, offline build with pinned Python dependencies, AppStream metainfo, and narrower sandbox permissions (no host config/data/cache access, so locally built Flatpaks start with fresh settings).
- AUR `hallucinate` PKGBUILD now packages 0.3.1 with a correct checksum; CI builds, lints and launches it in an Arch container.
- Minimum versions: PySide6 6.11.2, mutagen 1.48.1, keyring 25.7.0, setuptools 84 (build) and pytest 9.1.1 (tests); CI actions updated to checkout v7, setup-python v7 and upload-artifact v6.

## [0.3.1] - 2026-10-09

### Added
- Optional, theme-aware track format and approximate average-bitrate badges in song rows and now playing; configurable in Settings and off by default.
- Flatpak build and offscreen launch smoke test in CI, plus a stricter AppImage launch smoke test.

### Fixed
- Report detected codecs (including AAC vs ALAC and Vorbis vs Opus) separately from container extensions; legacy libraries are migrated and only ambiguous containers are rescanned.

## [0.3.0] - 2026-10-09

### Added
- Optional 24-band audio spectrum visualizer with worker-thread FFT processing, a dedicated UI page, and clean audio-tap shutdown.
- Flatpak manifest, native-architecture macOS release bundle workflow, and documentation of Qt/PipeWire output limitations.
- Drag-reorderable playback queue, play-next/add-to-queue, sleep timer and playback speed.
- ListenBrainz scrobbling and import of listening history from Last.fm/ListenBrainz.
- Discord Rich Presence with progress, artwork, privacy options and automatic reconnect.
- Listening statistics, a personal Home mix, genre/year/format filters and probable-duplicate detection.
- CLI playback controls, single-instance activation and optional desktop track-change notifications.
- Hallucinate branding, supplied logo and generated platform icons, Hallucinate color theme, `hallucinate` package/CLI, and first-run migration of the previous app's data, settings, cache and Last.fm credentials.
- Tests no longer touch the developer's real QSettings.

### Changed
- Require PySide6/Qt 6.8 or newer for audio-buffer processing.

## [0.2.0] - 2026-10-09

### Changed (performance)
- Library loading, search and model refreshes run on worker threads with their own SQLite connections; browse models update incrementally (row inserts/removes) instead of resetting.
- Play-all/album/artist actions are handled in Python, so large track lists never cross into QML; saved sessions keep a bounded queue window.
- Cover art is decoded and downscaled asynchronously by an `image://art` provider with an on-disk thumbnail cache.
- Artist lookups use an indexed folded-artist column (automatic migration).
- Theme switches cross-fade colors.
- 50k-track test: GUI-thread stalls during load/search stay far below 50 ms-class budgets in CI.

### Added
- Liked Songs and playlists; Recently played / Most played on Home.
- ReplayGain, crossfade and a 10-band FIR equalizer (numpy; audio is routed through a Qt audio tap while it is enabled).
- Tag editor (track/album), cover set/fetch (MusicBrainz + Cover Art Archive, optional embedding), and a synced lyrics panel (embedded, `.lrc`, LRCLIB).
- Mini player window and system tray icon (menu, tooltip, middle-click play/pause, close-to-tray option) in Settings → Desktop.
- Keyboard focus rings and accessible names/roles for buttons, rows and album cards; tooltips on icon buttons.
- `scripts/screenshots.py` renders README screenshots offscreen (also usable at `--scale 2` for HiDPI checks); screenshots and theme GIF in `docs/`.
- Scan progress bar, first-run "Choose music folder" flow, and loading/empty/error states (missing folders, unreadable files).

## [0.1.1] - 2026-10-09

### Added
- Windows build (PyInstaller onedir zip + Inno Setup installer) attached to releases; MPRIS skipped off Linux, Windows icon and config paths.
- AUR packaging (`hallucinate`, `hallucinate-git`) in `packaging/aur/`.
- AppImage build script and a release workflow that attaches it to tagged releases.
- Live-switchable file-backed themes (Dark, Light, Catppuccin Mocha/Latte, Nord,
  Gruvbox, Tokyo Night, Dracula), user themes, optional album-art accent.
- Last.fm scrobbling: keyring-backed auth, now-playing, offline retry queue.
- Format/playback/library hardening, MPRIS tests, manual QA checklist.
- CI (ruff + pytest), issue/PR templates, Dependabot.

## [0.1.0]

### Added
- Initial PySide6/QML music player: library scanning with SQLite FTS5 search,
  Spotify-style browse UI, queue, MPRIS2, Arch PKGBUILD.
