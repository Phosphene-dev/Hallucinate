import QtQuick
import QtQuick.Controls
import "."

// Ctrl+K: type to jump anywhere, run any command, or play something. Commands are matched fuzzily (letters in
// order, word starts count most); albums, artists and songs come from the library search.
Popup {
    id: cmdPalette  // (not "palette": every item has a palette property of its own, which a row would find first: #119)
    objectName: "commandPalette"
    property var win
    property var results: []
    property int current: 0
    parent: Overlay.overlay
    x: Math.round((parent.width - width) / 2)
    y: Math.round(parent.height * 0.12)
    width: Math.min(640, parent.width - 80)
    height: Math.min(field.height + 24 + Math.max(1, results.length) * 50 + 20, parent.height * 0.7)
    modal: true
    focus: true
    padding: 0
    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.35) }
    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 140 }
            NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: 160; easing.type: Easing.OutCubic }
        }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 100 } }
    background: Rectangle {
        radius: Theme.round(22)
        color: Theme.glassStrong
        Bevel {}
        border.width: 1
        border.color: Theme.strokeHi
    }

    function show() {
        field.text = ""
        rebuild()
        open()
        field.forceActiveFocus()
    }
    onClosed: {
        if (searched && win)  // the search page shows the library's results: put back what it was showing
            library.search(win.searchText())
        searched = false
        if (win) win.contentItem.forceActiveFocus()
    }

    // --- commands ------------------------------------------------------------------------
    function commands() {
        var w = win
        var c = [
            { t: qsTr("Home"), s: qsTr("Go to"), i: "home", run: () => w.go("home") },
            { t: qsTr("Albums"), s: qsTr("Go to"), i: "album", run: () => w.go("albums") },
            { t: qsTr("Artists"), s: qsTr("Go to"), i: "artist", run: () => w.go("artists") },
            { t: qsTr("Genres"), s: qsTr("Go to"), i: "genre", run: () => w.go("genres") },
            { t: qsTr("Songs"), s: qsTr("Go to"), i: "songs", run: () => w.go("songs") },
            { f: "folders", t: qsTr("Folders"), s: qsTr("Go to  ·  browse by folder"), i: "folder", run: () => w.go("folders") },
            { f: "liked", t: qsTr("Liked Songs"), s: qsTr("Go to"), i: "heart", run: () => w.go("liked") },
            { f: "stats", t: qsTr("Stats"), s: qsTr("Go to"), i: "stats", run: () => w.go("stats") },
            { f: "history", t: qsTr("History"), s: qsTr("Go to"), i: "history", run: () => w.go("history") },
            { f: "recap", t: qsTr("Recap"), s: qsTr("Go to  ·  your week, month or year"), i: "recap", run: () => w.go("recap") },
            { f: "discover", t: qsTr("Discover"), s: qsTr("Go to  ·  daily mixes and music to find again"), i: "discover", run: () => w.go("discover") },
            { f: "podcasts", t: qsTr("Podcasts"), s: qsTr("Go to  ·  your shows"), i: "podcast", run: () => w.go("podcasts") },
            { f: "stations", t: qsTr("Internet radio"), s: qsTr("Go to  ·  your stations"), i: "station", run: () => w.go("stations") },
            { f: "visualizer", t: qsTr("Visualizer"), s: qsTr("Go to"), i: "wave", run: () => w.go("visualizer") },
            { t: qsTr("Settings"), s: qsTr("Go to"), i: "settings", run: () => w.go("settings") },
            { f: "health", t: qsTr("Library health"), s: qsTr("Go to"), i: "health", run: () => w.go("health") },
            { t: qsTr("Colour wall"), s: qsTr("Albums"), i: "album", run: () => { shell.setUiValue("albumsView", "colour"); w.go("albums") } },
            { t: qsTr("Timeline"), s: qsTr("Albums"), i: "album", run: () => { shell.setUiValue("albumsView", "timeline"); w.go("albums") } },
            { t: player.playing ? qsTr("Pause") : qsTr("Play"), s: qsTr("Playback  ·  Space"), i: player.playing ? "pause" : "play", run: () => player.toggle() },
            { t: qsTr("Next track"), s: qsTr("Playback  ·  N"), i: "next", run: () => player.next() },
            { t: qsTr("Previous track"), s: qsTr("Playback  ·  P"), i: "prev", run: () => player.previous() },
            { t: player.shuffle ? qsTr("Shuffle off") : qsTr("Shuffle on"), s: qsTr("Playback  ·  S"), i: "shuffle", run: () => player.toggleShuffle() },
            { t: qsTr("Change repeat"), s: qsTr("Playback  ·  R"), i: "repeat", run: () => player.cycleRepeat() },
            { f: "liked", t: qsTr("Like or unlike what's playing"), s: qsTr("Playback  ·  H"), i: "heart", run: () => Nav.likePlaying(true) },
            { t: player.loopB >= 0 ? qsTr("Stop looping") : player.loopA >= 0 ? qsTr("Loop: mark the end here (B)") : qsTr("Loop a part: mark the start here (A)"), s: qsTr("Playback  ·  B"), i: "repeat", run: () => Nav.markLoop() },
            { t: player.sleepAfterTrack ? qsTr("Play on after this song") : qsTr("Stop after this song"), s: qsTr("Playback  ·  E"), i: "pause", run: () => Nav.stopAfterPlaying() },
            { t: player.radio ? qsTr("Radio off") : qsTr("Radio on"), s: qsTr("Keep playing similar songs"), i: "radio", run: () => player.setRadio(!player.radio) },
            { t: qsTr("Now playing"), s: qsTr("View  ·  F"), i: "fullscreen", run: () => Nav.toggleNowPlaying() },
            { t: qsTr("Queue"), s: qsTr("View  ·  Q"), i: "queue", run: () => { w.queueOpen = !w.queueOpen; if (w.queueOpen) w.lyricsOpen = false } },
            { f: "lyrics", t: qsTr("Lyrics"), s: qsTr("View  ·  L"), i: "note", run: () => { w.lyricsOpen = !w.lyricsOpen; if (w.lyricsOpen) w.queueOpen = false } },
            { t: qsTr("Mini player"), s: qsTr("View  ·  Ctrl+M"), i: "expand", run: () => shell.toggleMini() },
            { t: shell.sidebarCollapsed ? qsTr("Expand sidebar") : qsTr("Collapse sidebar"), s: qsTr("View"), i: "sidebar", run: () => shell.setSidebarCollapsed(!shell.sidebarCollapsed) },
            { t: qsTr("Play a random album"), s: qsTr("Library"), i: "dice", run: () => { var a = library.randomAlbum(""); if (a.album_key) library.playAlbum(a.album_key, 0) } },
            { t: qsTr("Rescan library"), s: qsTr("Library"), i: "search", run: () => library.rescan() },
            { t: qsTr("New playlist"), s: qsTr("Playlists"), i: "plus", run: () => w.newPlaylist() },
            { t: qsTr("New smart playlist"), s: qsTr("Playlists"), i: "smartlist", run: () => Nav.newSmartPlaylist() },
            { t: qsTr("Import playlist file"), s: qsTr("Playlists  ·  M3U, M3U8, PLS"), i: "playlist", run: () => Nav.importPlaylist() },
            { t: qsTr("Back"), s: qsTr("Go to  ·  Alt+Left"), i: "back", run: () => w.goBack() },
            { t: qsTr("Forward"), s: qsTr("Go to  ·  Alt+Right"), i: "next", run: () => w.goForward() },
            { t: qsTr("Find duplicates"), s: qsTr("Library  ·  songs that look the same"), i: "duplicates", run: () => {
                w.go("songs")
                var p = w.findItem("pageStack").currentItem
                if (p && p.duplicatesVisible !== undefined) { p.duplicatesVisible = true; library.findDuplicates() }
            } },
        ]
        if (shell.features.casting !== false) {  // casting: the devices last found, and finding more
            if (casting.active)
                c.push({ t: qsTr("Play here instead"), s: qsTr("Casting  ·  playing on %1").arg(casting.deviceName), i: "computer", run: () => casting.stopCasting() })
            for (var d = 0; d < casting.devices.length; d++) {
                var dev = casting.devices[d]
                if (!dev.active && !dev.unsupported)
                    c.push({ t: qsTr("Play on %1").arg(dev.name), s: qsTr("Casting"), i: Theme.castIcon(dev.kind), run: ((id) => () => casting.castTo(id))(dev.id) })
            }
            c.push({ t: qsTr("Look for devices to play on"), s: qsTr("Casting  ·  Chromecast, DLNA/UPnP, AirPlay, Snapcast"), i: "cast", run: () => casting.refresh() })
        }
        if (player.hasTrack) {
            c.push({ t: qsTr("Go to what's playing"), s: qsTr("Go to  ·  its album, station or show"), i: "album", run: () => Nav.goToPlaying() })
            var cur = player.current
            if (!(cur.kind || "").length && cur.path && shell.features.liked !== false) {
                var liked = userLib.likesRevision >= 0 && userLib.isLiked(cur.path)
                c.push({ t: liked ? qsTr("Unlike this song") : qsTr("Like this song"), s: qsTr("Playback") + "  ·  " + (cur.title || ""), i: "heart",
                         run: () => userLib.toggleLike(cur.path) })
            }
        }
        var styles = [["liquid", qsTr("Liquid")], ["aurora", qsTr("Aurora")], ["nebula", qsTr("Nebula")], ["halo", qsTr("Halo")], ["waves", qsTr("Waves")], ["bars", qsTr("Bars")]]
        styles.forEach(st => c.push({ t: qsTr("Visualizer: %1").arg(st[1]), s: qsTr("Style"), i: "wave", run: () => shell.setVisualizerStyle(st[0]) }))
        themeManager.availableThemes.forEach(name => c.push({ t: qsTr("Theme: %1").arg(name), s: qsTr("Appearance"), i: "settings", run: () => themeManager.selectTheme(name) }))
        for (var p = 0; p < userLib.playlists.count; p++) {
            var pl = userLib.playlists.get(p)
            c.push({ t: pl.name, s: qsTr("Playlist"), i: "playlist", run: ((id) => () => Nav.openPlaylist(id))(pl.id) })
        }
        for (p = 0; p < userLib.smartPlaylists.count; p++) {
            var sp = userLib.smartPlaylists.get(p)
            c.push({ t: sp.name, s: qsTr("Smart playlist"), i: "smartlist", run: ((id, n) => () => Nav.openSmartPlaylist(id, n))(sp.id, sp.name) })
        }
        return c.filter(x => !x.f || shell.features[x.f] !== false)
    }

    // Letters of the query in order; word starts and consecutive letters score higher. -1 when no match.
    function score(text, query) {
        var t = text.toLowerCase(), q = query.toLowerCase()
        if (!q.length) return 0
        var at = t.indexOf(q)
        if (at === 0) return 1000 - t.length
        if (at > 0 && /\W/.test(t[at - 1])) return 800 - t.length
        var s = 0, ti = 0, run = 0
        for (var qi = 0; qi < q.length; qi++) {
            var found = false
            for (; ti < t.length; ti++) {
                if (t[ti] === q[qi]) {
                    var wordStart = ti === 0 || /\W/.test(t[ti - 1])
                    run = (run > 0 && ti > 0 && t[ti - 1] === q[qi - 1]) ? run + 1 : 1
                    s += 10 + (wordStart ? 25 : 0) + run * 4
                    ti++
                    found = true
                    break
                }
            }
            if (!found) return -1
        }
        // scattered letters are noise: ask for word starts or runs to back a subsequence match
        return s >= q.length * 24 ? s - t.length : -1
    }

    function rebuild() {
        var q = field.text.trim()
        var out = []
        var cmds = commands()
        if (!q.length) {
            out = cmds.slice(0, 12)
        } else {
            out = cmds.map(c => ({ c: c, s: score(c.t + " " + c.s, q) }))
                      .filter(x => x.s >= 0).sort((a, b) => b.s - a.s).slice(0, 6).map(x => x.c)
            // genres, from the full list (the library search doesn't look at them)
            library.genreList.map(g => ({ g: g, s: score(g.name, q) })).filter(x => x.s >= 0)
                .sort((a, b) => b.s - a.s).slice(0, 3).forEach(x => out.push({
                    t: x.g.name, s: qsTr("Genre") + "  ·  " + Theme.counted(qsTr("%n song(s)", "", x.g.tracks), x.g.tracks), i: "note",
                    run: ((n) => () => Nav.openGenre(n))(x.g.name) }))
            library.composerList.map(c => ({ c: c, s: score(c.name, q) })).filter(x => x.s >= 0)
                .sort((a, b) => b.s - a.s).slice(0, 2).forEach(x => out.push({
                    t: x.c.name, s: qsTr("Composer") + "  ·  " + Theme.counted(qsTr("%n song(s)", "", x.c.tracks), x.c.tracks), i: "note",
                    run: ((n) => () => Nav.openComposer(n))(x.c.name) }))
            var m = library.searchAlbums
            for (var i = 0; i < Math.min(4, m.count); i++) {
                var a = m.get(i)
                out.push({ t: a.album, s: qsTr("Album") + "  ·  " + a.album_artist, art: a.artUrl, run: ((k) => () => Nav.openAlbum(k))(a.album_key) })
            }
            m = library.searchArtists
            for (i = 0; i < Math.min(3, m.count); i++) {
                var r = m.get(i)
                out.push({ t: r.name, s: qsTr("Artist"), art: r.artUrl, round: true, run: ((n) => () => Nav.openArtist(n))(r.name) })
            }
            m = library.searchTracks
            for (i = 0; i < Math.min(5, m.count); i++) {
                var tr = m.get(i)
                out.push({ t: tr.title, s: qsTr("Song") + "  ·  " + tr.artist, art: tr.artUrl, run: ((ix) => () => library.playSearchTracks(ix))(i) })
            }
        }
        results = out
        current = 0
    }
    function runCurrent() {
        if (current < 0 || current >= results.length) return
        var item = results[current]
        close()
        item.run()
    }

    property bool searched: false  // the palette used the library's search, so the page's results need restoring
    Timer { id: searchDelay; interval: 110; onTriggered: { cmdPalette.searched = true; library.search(field.text); cmdPalette.rebuild() } }
    Connections {
        target: library.searchTracks
        enabled: cmdPalette.opened
        function onCountChanged() { cmdPalette.rebuild() }
    }
    Connections {
        target: library.searchAlbums
        enabled: cmdPalette.opened
        function onCountChanged() { cmdPalette.rebuild() }
    }

    contentItem: Column {
        TextField {
            id: field
            objectName: "paletteField"
            width: parent.width
            height: 58
            placeholderText: qsTr("Type a command, page, album, artist or song…")
            placeholderTextColor: Theme.textDim
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSize(16)
            leftPadding: 52
            rightPadding: 18
            background: Item {
                Icon { x: 20; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18; name: "search"; color: Theme.accent }
                Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: Theme.stroke }
            }
            onTextEdited: { cmdPalette.rebuild(); searchDelay.restart() }
            Keys.onDownPressed: { cmdPalette.current = Math.min(cmdPalette.results.length - 1, cmdPalette.current + 1); list.positionViewAtIndex(cmdPalette.current, ListView.Contain) }
            Keys.onUpPressed: { cmdPalette.current = Math.max(0, cmdPalette.current - 1); list.positionViewAtIndex(cmdPalette.current, ListView.Contain) }
            Keys.onReturnPressed: cmdPalette.runCurrent()
            Keys.onEnterPressed: cmdPalette.runCurrent()
            Keys.onEscapePressed: cmdPalette.close()
        }
        ListView {
            WheelScroll {}  // the mouse wheel: even notches, hi-res wheels too
            id: list
            objectName: "paletteResults"
            width: parent.width
            height: cmdPalette.height - field.height
            topMargin: 8; bottomMargin: 8
            leftMargin: 8; rightMargin: 8  // a ListView ignores its rows' own x
            clip: true
            model: cmdPalette.results
            boundsBehavior: Flickable.StopAtBounds
            delegate: Rectangle {
                required property var modelData
                required property int index
                width: list.width - list.leftMargin - list.rightMargin
                height: 50
                radius: Theme.round(12)
                color: index === cmdPalette.current ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18) : "transparent"
                Item {
                    id: lead
                    x: 12; width: 32; height: 32
                    anchors.verticalCenter: parent.verticalCenter
                    Icon {
                        anchors.centerIn: parent
                        visible: !modelData.art && modelData.i !== undefined
                        width: 18; height: 18
                        name: modelData.i || ""
                        color: index === cmdPalette.current ? Theme.accent : Theme.textDim
                    }
                    Cover {
                        anchors.fill: parent
                        visible: modelData.art !== undefined
                        radius: modelData.round ? 16 : 7
                        source: modelData.art || ""
                        fallback: (modelData.t || "?").charAt(0)
                    }
                }
                Text {
                    textFormat: Text.PlainText
                    anchors { left: lead.right; leftMargin: 14; right: sub.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                    text: modelData.t
                    color: Theme.text
                    elide: Text.ElideRight
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSize(14)
                    font.weight: index === cmdPalette.current ? Font.DemiBold : Font.Normal
                }
                Text {
                    textFormat: Text.PlainText
                    id: sub
                    anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
                    width: Math.min(implicitWidth, parent.width * 0.42)
                    horizontalAlignment: Text.AlignRight
                    text: modelData.s || ""
                    color: Theme.textDim
                    elide: Text.ElideRight
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSize(12)
                }
                MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onEntered: cmdPalette.current = index
                    onClicked: { cmdPalette.current = index; cmdPalette.runCurrent() }
                }
            }
            Text {
                textFormat: Text.PlainText
                anchors.centerIn: parent
                visible: cmdPalette.results.length === 0
                text: qsTr("Nothing matches")
                color: Theme.textDim
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSize(13)
            }
        }
    }
}
