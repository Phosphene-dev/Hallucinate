import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Effects
import QtCore
import "."

ApplicationWindow {
    id: window
    // as it was left (#153); maximized and the place on screen are put back once it's shown (shell.setWindow)
    width: shell.windowSize.width
    height: shell.windowSize.height
    minimumWidth: 900
    minimumHeight: 600
    visible: true
    // The title bar built into the window (Settings → Desktop) means no system frame around it
    flags: shell.customTitleBar ? (Qt.Window | Qt.FramelessWindowHint) : Qt.Window
    title: player.hasTrack ? player.current.title + " — " + player.current.artist : qsTr("Hallucinate")
    // Rounded corners (#151): with the title bar built in, the window draws its own edge, rounded to sit around the
    // panels inside it (their radius and the gap between them and the edge), so the curves follow each other.
    // Square when it fills the screen (maximized, full screen, tiled), in themes with square corners, where the
    // graphics can't mask (software rendering), or when switched off in Settings → Desktop.
    readonly property real cornerRadius: shell.customTitleBar && shell.ui.roundWindow !== "0"
        && visibility === Window.Windowed && GraphicsInfo.api !== GraphicsInfo.Software && Theme.round(24) > 0
        ? Theme.round(24) + 10 : 0
    color: cornerRadius > 0 ? "transparent" : Theme.bg
    background: Rectangle { color: Theme.bg; radius: window.cornerRadius; antialiasing: true }

    palette.window: Theme.bg
    palette.windowText: Theme.text
    palette.base: Theme.surface
    palette.text: Theme.text
    palette.button: Theme.surface
    palette.buttonText: Theme.text
    palette.highlight: Theme.accent
    palette.highlightedText: Theme.onAccent
    palette.placeholderText: Theme.textDim

    property string section: "home"
    property bool queueOpen: false
    property bool lyricsOpen: false
    // A feature switched off while it's showing: leave its page and close its panels
    Connections {
        target: shell
        function onFeaturesChanged() {
            if (!window.featureOn(window.section)) window.go("home")
            if (!window.featureOn("lyrics")) { window.lyricsOpen = false; nowPlaying.lyricsMode = false }
        }
    }
    Connections {  // a page picked in the tray menu
        target: shell
        function onNavigateRequested(page) { nowPlaying.open = false; window.go(page) }
    }
    Connections {  // playback paused because the headphones went away
        target: player
        function onNotice(text) { toast.show(text) }
    }
    Connections {  // casting: connected, lost, couldn't connect
        target: casting
        function onNotice(text) { toast.show(text) }
        // quit while playing on a device: it's offered again once found
        function onReconnectOffered(name, id) {
            toast.show(qsTr("Play on %1 again?").arg(name), 0, qsTr("Play there"), function () { casting.castTo(id) })
        }
    }
    Connections {  // Discover: "Not interested", with Undo
        target: discover
        function onUndoable(text) { toast.show(text, 0, qsTr("Undo"), function () { discover.undo() }) }
    }
    Connections {  // Discover online and the wishlist: what was added, ticked off or not found
        target: typeof onlineDiscover !== "undefined" ? onlineDiscover : null
        function onMessage(text) { toast.show(text) }
    }
    Connections {  // Sounds like this: what it's doing, and when it couldn't
        target: typeof soundsLike !== "undefined" ? soundsLike : null
        function onMessage(text) { toast.show(text) }
        function onFlowDone(kind, moved, unmeasured) {
            var text = kind === "queue" ? qsTr("Upcoming songs put in a smooth order") : qsTr("Playlist put in a smooth order")
            if (unmeasured > 0)
                text += " " + Theme.counted(qsTr("(%n song(s) not listened to yet went to the end)", "", unmeasured), unmeasured)
            Nav.notifyAction(text, qsTr("Undo"), kind === "queue" ? function () { player.undoQueue() }
                                                                  : function () { soundsLike.undoFlowPlaylist() })
        }
    }
    Connections {  // handoff: paired, handed over, carrying on from another computer
        target: handoff
        function onNotice(text) { toast.show(text) }
    }
    Connections {  // music servers say how adding and syncing went
        target: servers
        function onMessage(text) { toast.show(text) }
    }

    function pageFor(name) {
        switch (name) {
        case "albums": return albumsPage
        case "artists": return artistsPage
        case "genres": return genresPage
        case "songs": return songsPage
        case "stats": return statsPage
        case "history": return historyPage
        case "health": return healthPage
        case "recap": return recapPage
        case "discover": return discoverPage
        case "folders": return foldersPage
        case "visualizer": return visualizerPage
        case "settings": return settingsPage
        case "liked": return likedPage
        case "stations": return stationsPage
        case "podcasts": return podcastsPage
        default: return homePage
        }
    }
    // Browser-style history across every page: Back (the back button, Alt+Left, the mouse's back button) and
    // Forward (Alt+Right, the mouse's forward button) walk through the pages visited, sections included.
    property var route: ({ kind: "section", name: "home" })
    property var backRoutes: []
    property var forwardRoutes: []
    property bool replaying: false
    function sameRoute(a, b) { return a && b && JSON.stringify(a) === JSON.stringify(b) }
    // Where each page was scrolled, by route, so going back to a page (or forward again) lands where you were.
    // The main lists (Albums, Artists, Songs, Genres...) keep theirs after a restart too (#164), unless Settings →
    // Appearance says not to. (Not Folders: where it was depends on the folder open, and it starts at the top one.)
    property var scrollMemory: ({})
    readonly property bool keepScroll: shell.ui.keepScroll !== "0"  // i18n: keep
    function persistable(r) { return !!r && r.kind === "section" && ["albums", "artists", "songs", "genres", "liked", "composers"].indexOf(r.name) >= 0 }
    function flickOf(item, depth) {
        if (!item || (depth || 0) > 6) return null
        if (item.contentY !== undefined && item.flickableDirection !== undefined && item.contentHeight > item.height)
            return item
        for (var i = 0; i < item.children.length; i++) {
            var f = flickOf(item.children[i], (depth || 0) + 1)
            if (f) return f
        }
        return null
    }
    property string savedScroll: ""
    function saveScroll() {
        var f = flickOf(stack.currentItem)
        if (!f) return
        var m = scrollMemory
        m[JSON.stringify(route)] = f.contentY
        scrollMemory = m
        if (keepScroll && persistable(route)) {
            var kept = {}
            for (var k in m) { var r = JSON.parse(k); if (persistable(r)) kept[r.name] = Math.round(m[k]) }
            var text = JSON.stringify(kept)
            if (text !== savedScroll) { savedScroll = text; shell.saveScrollPositions(text) }
        }
    }
    function loadScroll() {
        if (!keepScroll) return
        try {
            var kept = JSON.parse(shell.scrollPositions()), m = {}
            for (var name in kept) m[JSON.stringify({ kind: "section", name: name })] = kept[name]
            scrollMemory = m
            savedScroll = JSON.stringify(kept)
        } catch (e) {}
    }
    // (now and then while a main list is showing, so a quit straight from it still finds it there next time)
    Timer { interval: 2000; repeat: true; running: window.keepScroll && window.persistable(window.route) && window.active; onTriggered: window.saveScroll() }
    // Back on a page: scrolled where it was. A big list fills in over a moment, so this keeps trying (for up to
    // three seconds) until the list is long enough to reach the spot, and stops as soon as you scroll yourself.
    Timer {
        id: restoreScroll
        interval: 80
        repeat: true
        property int tries: 0
        property real placed: -1
        onTriggered: {
            var y = window.scrollMemory[JSON.stringify(window.route)]
            var f = window.flickOf(stack.currentItem)
            tries++
            if (y === undefined || tries > 38) { stop(); return }
            if (!f) return
            if (placed >= 0 && Math.abs(f.contentY - placed) > 1) { stop(); return }  // moved since: yours
            var top = f.originY - (f.topMargin || 0)
            var bottom = Math.max(top, f.originY + f.contentHeight + (f.bottomMargin || 0) - f.height)
            f.contentY = Math.max(top, Math.min(y, bottom))
            placed = f.contentY
            if (y <= bottom + 1) stop()  // there
        }
    }
    function remember(next) {
        saveScroll()
        if (!replaying && !sameRoute(route, next)) {
            backRoutes = backRoutes.concat([route]).slice(-100)
            forwardRoutes = []
        }
        route = next
    }
    function routeOf(item, depth) {
        if (!item) return null
        if (item.albumKey !== undefined && item.objectName !== "search" && item.albumKey) return { kind: "album", key: item.albumKey }
        if (item.artistName !== undefined && item.artistName) return { kind: "artist", name: item.artistName }
        if (item.genreName !== undefined && item.genreName) return { kind: "genre", name: item.genreName }
        if (item.composerName !== undefined && item.composerName) return { kind: "composer", name: item.composerName }
        if (item.podcastId !== undefined && item.podcastId) return { kind: "podcast", id: item.podcastId }
        return depth === 0 ? route0 : null
    }
    property var route0: ({ kind: "section", name: "home" })  // what sits at the bottom of the page stack
    function visit(r) {
        replaying = true
        if (r.kind === "section") go(r.name)
        else if (r.kind === "playlist") openPlaylist(r.id, r.name)
        else if (r.kind === "smart") openSmartPlaylist(r.id, r.name)
        else if (r.kind === "album") openAlbum(r.key)
        else if (r.kind === "artist") openArtist(r.name)
        else if (r.kind === "genre") openGenre(r.name)
        else if (r.kind === "composer") openComposer(r.name)
        else if (r.kind === "podcast") openPodcast(r.id)
        route = r
        replaying = false
    }
    function goBack() {
        if (stack.currentItem && stack.currentItem.objectName === "search") { searchField.text = ""; return }
        if (!backRoutes.length) return
        var target = backRoutes[backRoutes.length - 1]
        backRoutes = backRoutes.slice(0, -1)
        forwardRoutes = forwardRoutes.concat([route])
        var under = stack.depth > 1 ? stack.get(stack.depth - 2) : null
        // An album or artist opened from the search results: Back goes to those results, still typed in
        if (under && under.objectName === "search") {
            stack.pop()
            route = target
            return
        }
        if (under && sameRoute(routeOf(under, stack.depth - 2), target)) {
            stack.pop()  // the page is still there underneath, scrolled where it was
            route = target
        } else visit(target)
    }
    function forgetRoute(kind, id) {  // a deleted playlist or unfollowed show: Back and Forward skip it
        var keep = function (r) { return !(r.kind === kind && r.id === id) }
        backRoutes = backRoutes.filter(keep)
        forwardRoutes = forwardRoutes.filter(keep)
    }
    function goForward() {
        if (!forwardRoutes.length) return
        var target = forwardRoutes[forwardRoutes.length - 1]
        forwardRoutes = forwardRoutes.slice(0, -1)
        backRoutes = backRoutes.concat([route])
        visit(target)
    }

    // For tests and tools: an item by objectName anywhere in the window (Repeater rows included), and the
    // names of the visible ones that start with `prefix`.
    function findItem(name, root) {
        root = root || window.contentItem
        if (root.objectName === name) return root
        for (var i = 0; i < root.children.length; i++) {
            var found = findItem(name, root.children[i])
            if (found) return found
        }
        return null
    }
    function visibleNames(prefix, root) {
        root = root || window.contentItem
        if (!root.visible) return []
        var out = root.objectName.indexOf(prefix) === 0 ? [root.objectName] : []
        for (var i = 0; i < root.children.length; i++) out = out.concat(visibleNames(prefix, root.children[i]))
        return out
    }
    function visibleTexts(root) {
        // Every visible piece of text, for tests; the Features switches themselves are left out.
        root = root || window.contentItem
        if (!root.visible || root.opacity === 0 || root.objectName.indexOf("feature_") === 0) return []
        var out = typeof root.text === "string" && root.text.length ? [root.text] : []
        for (var i = 0; i < root.children.length; i++) out = out.concat(visibleTexts(root.children[i]))
        return out
    }
    function pastTheEdge(root, clipped, edge, inPage) {
        // For tests: visible, unclipped things that reach past the window's right edge (2 px: the outline), or
        // past the right edge of the page they scroll in (a page that scrolls up and down cuts them off there).
        root = root || window.contentItem
        if (edge === undefined || edge === null) edge = window.width
        if (!root.visible || root.opacity === 0 || root.decoration === true) return []
        var out = []
        var cls = root.toString()
        var plain = cls.indexOf("QQuickItem") === 0 || cls.indexOf("QQuickRepeater") === 0
        if (!clipped && root.width > 0 && root.height > 0 && !plain) {
            var box = root.mapToItem(null, 0, 0, root.width, root.height)
            if (box.x + box.width > edge + 3 && (inPage || box.x < edge))
                out.push((root.objectName || cls.split("_QML")[0].split("(")[0])
                         + (typeof root.text === "string" && root.text ? " “" + root.text + "”" : "")
                         + " reaches x=" + Math.round(box.x + box.width) + (inPage ? " in a page ending at x=" + Math.round(edge) : ""))  // i18n: keep (a layout check for tests)
        }
        // A list, a popup or something that scrolls sideways hides what's past its edge on purpose. Anything
        // else that clips (a page, one that scrolls up and down) cuts off what reaches past its right edge.
        var sideways = root.flickableDirection !== undefined && root.contentWidth > root.width + 1
        if (/^QQuick(ListView|GridView|PopupItem)/.test(cls) || root.currentIndex !== undefined && root.flickableDirection !== undefined || sideways) {
            clipped = true
        } else if (!clipped && (root.clip || root.flickableDirection !== undefined) && root.width > 0) {
            var page = root.mapToItem(null, 0, 0, root.width, root.height)
            edge = Math.min(edge, page.x + page.width)
            inPage = true
        }
        for (var i = 0; i < root.children.length; i++)
            out = out.concat(pastTheEdge(root.children[i], clipped, edge, inPage))
        return out
    }
    function searchText() { return searchField.text }
    function featureOn(name) { return shell.features[name] !== false }  // pages that aren't features are always on
    function go(name) {
        if (!featureOn(name)) name = "home"
        remember({ kind: "section", name: name })
        route0 = route
        section = name
        if (shell.startPage === "last") shell.setUiValue("lastPage", name)
        stack.clear()
        stack.push(keptPage(name) || pageFor(name))
        if (searchField.text.length > 0) searchField.text = ""
    }
    // The heaviest pages are made once and kept, hidden, between visits: made from nothing each time they took a
    // fifth of a second or more to open on a big library. Coming back is quick, and finds them as they were left.
    readonly property var keptNames: ["settings", "stats", "discover", "history", "health"]
    property var keptPages: ({})
    function keptPage(name) {
        if (keptNames.indexOf(name) < 0) return null
        if (!keptPages[name]) keptPages[name] = pageFor(name).createObject(keptHolder, { visible: false })
        return keptPages[name]
    }
    Item { id: keptHolder; visible: false }  // (where kept pages wait while another page shows)
    function openPlaylist(id, name) {
        remember({ kind: "playlist", id: id, name: name })
        route0 = route
        section = "pl" + id
        stack.clear()
        stack.push(playlistPage, { playlistId: id, playlistName: name })
        if (searchField.text.length > 0) searchField.text = ""
    }
    function openSmartPlaylist(id, name) {
        remember({ kind: "smart", id: id, name: name })
        route0 = route
        section = "smart" + id
        stack.clear()
        stack.push(smartPlaylistPage, { smartId: id, playlistName: name })
        if (searchField.text.length > 0) searchField.text = ""
    }
    function newPlaylist() { createDlg.open() }
    // Already on that album's or artist's page (a link to it on the page itself): stay, don't stack a copy
    function openAlbum(key) {
        if (!key) return
        if (stack.currentItem && stack.currentItem.objectName === "album" && stack.currentItem.albumKey === key) return
        remember({ kind: "album", key: key })
        stack.push(albumDetail, { albumKey: key })
    }
    function openArtist(name) {
        if (!name) return
        if (stack.currentItem && stack.currentItem.objectName === "artist" && stack.currentItem.artistName === name) return
        remember({ kind: "artist", name: name })
        stack.push(artistDetail, { artistName: name })
    }
    function openGenre(name) {
        if (!name) return
        if (stack.currentItem && stack.currentItem.genreName === name) return
        remember({ kind: "genre", name: name })
        stack.push(genreDetail, { genreName: name })
    }
    function openComposer(name) {
        if (!name) return
        if (stack.currentItem && stack.currentItem.composerName === name) return
        remember({ kind: "composer", name: name })
        stack.push(composerDetail, { composerName: name })
    }
    function openPodcast(id) {
        if (!featureOn("podcasts")) return
        if (section !== "podcasts") go("podcasts")
        remember({ kind: "podcast", id: id })
        stack.push(podcastDetail, { podcastId: id })
    }
    function showSearch() {
        if (stack.currentItem && stack.currentItem.objectName === "search") return
        stack.push(searchPage, { query: searchField.text })
    }

    Component { id: homePage; HomePage {} }
    Component { id: albumsPage; AlbumsPage {} }
    Component { id: artistsPage; ArtistsPage {} }
    Component { id: songsPage; SongsPage {} }
    Component { id: statsPage; StatsPage {} }
    Component { id: historyPage; HistoryPage {} }
    Component { id: healthPage; HealthPage {} }
    Component { id: recapPage; RecapPage {} }
    Component { id: discoverPage; DiscoverPage {} }
    Component { id: foldersPage; FoldersPage {} }
    Component { id: visualizerPage; VisualizerPage {} }
    Component { id: settingsPage; SettingsPage {} }
    Component { id: likedPage; PlaylistPage { liked: true } }
    Component { id: genresPage; GenresPage {} }
    Component { id: stationsPage; StationsPage {} }
    Component { id: podcastsPage; PodcastsPage {} }
    Component { id: podcastDetail; PodcastPage {} }
    Component { id: playlistPage; PlaylistPage {} }
    Component { id: smartPlaylistPage; SmartPlaylistPage {} }
    Component { id: searchPage; SearchPage {} }
    Component { id: albumDetail; AlbumDetailPage {} }
    Component { id: artistDetail; ArtistDetailPage {} }
    Component { id: genreDetail; GenrePage {} }
    Component { id: composerDetail; ComposerPage {} }

    Connections {
        target: Nav
        function onOpenAlbum(key) { window.openAlbum(key) }
        function onOpenArtist(name) { window.openArtist(name) }
        function onOpenGenre(name) { window.openGenre(name) }
        function onOpenComposer(name) { window.openComposer(name) }
        function onOpenPodcast(id) { window.openPodcast(id) }
        function onGoToPlaying() {
            if (!player.hasTrack) return
            var c = player.current
            if (c.kind === "station") window.go("stations")
            else if (c.kind === "episode") window.openPodcast(c.podcast_id)
            else if (c.album_key) window.openAlbum(c.album_key)
        }
        function onOpenSettings() { window.go("settings") }
        function onOpenSettingsAt(section) {
            window.go("settings")
            Qt.callLater(function () { var p = stack.currentItem; if (p && p.jumpToId) p.jumpToId(section) })
        }
        function onOpenLiked() { window.go("liked") }
        function onGoHome() { window.go("home") }
        function onOpenPage(name) { window.go(name) }
        function onOpenHistory(day) {
            if (!window.featureOn("history")) return
            window.go("history")
            if (day.length && stack.currentItem) stack.currentItem.period = "day:" + day
        }
        function onOpenPlaylist(id) {
            var name = ""
            for (var i = 0; i < userLib.playlists.count; i++) if (userLib.playlists.get(i).id === id) name = userLib.playlists.get(i).name
            window.openPlaylist(id, name)
        }
        function onOpenSmartPlaylist(id, name) { window.openSmartPlaylist(id, name) }
        function onEditSmartPlaylist(id, name) { smartEditor.openEdit(id, name) }
        function onEditTags(path) { tagEditor.editTrack(path) }
        function onEditAlbum(key) { tagEditor.editAlbum(key) }
        function onSearch(text) { searchField.text = text; searchField.forceActiveFocus() }
        function onFindAlbumGenre(key) { tagEditor.editAlbum(key); if (tagEditor.albumKey === key) tagEditor.findGenre() }
        function onEditTagsMany(paths) { tagEditor.editTracks(paths) }
        function onTagsFromNames(paths) { nameTagsDlg.show(paths) }
        function onArtistMenu(name) { if (name) collectionMenu.showArtist(name) }
        function onFolderMenu(path, name) { if (path) collectionMenu.showFolder(path, name) }
        function onOpenSpectrum(path) { spectrumWindow.analyse(path) }
        function onNewPlaylistWith(paths) { createDlg.paths = paths; createDlg.open() }
        function onTrackMenu(path, title, context, index) {
            // on a song (or a play) that's part of a selection, the menu acts on the whole selection
            var inIt = Selection.count > 1 && Selection.domain === "music"
                       && (Selection.has("song", path) || Selection.items.some(function (i) { return i.kind === "history" && i.path === path }))
            if (inIt) trackMenu.showMany(Selection.songPaths(), context)
            else trackMenu.show(path, title, context, index)
        }
        function onDeleteInList(context, path, index) {
            if (context === "liked") {
                var many = Selection.count > 1 && Selection.has("song", path)
                var paths = many ? Selection.paths.slice() : [path]
                userLib.setLikedPaths(paths, false)
                if (many) Selection.clear()
                Nav.notifyAction(paths.length === 1 ? qsTr("Removed from Liked Songs") : Theme.counted(qsTr("%n song(s) removed from Liked Songs", "", paths.length), paths.length),
                                 qsTr("Undo"), function () { userLib.setLikedPaths(paths, true) })
                return
            }
            if (context !== "playlist") return
            if (Selection.count > 1 && Selection.has("song", path) && Selection.origin === "playlist:" + userLib.currentPlaylist)
                trackMenu.removePathsFromPlaylist(Selection.paths.slice())
            else trackMenu.removeFromPlaylist([index])
        }
        function onAddToPlaylist(pid, name, paths, what) {
            paths = paths.filter(function (p, i) { return p && paths.indexOf(p) === i })
            var mode = shell.ui.playlistDuplicates || "skip"
            var held = mode === "add" ? [] : userLib.pathsInPlaylist(pid, paths)
            if (mode === "ask" && held.length) { dupDlg.ask(pid, name, paths, held, what); return }
            var fresh = paths.filter(function (p) { return held.indexOf(p) < 0 })
            if (fresh.length) userLib.addPathsToPlaylist(pid, fresh)
            var n = function (k) { return Theme.counted(qsTr("%n song(s)", "", k), k) }
            var label = fresh.length === paths.length && what ? what : n(fresh.length)
            if (!held.length) { toast.show(qsTr("%1 added to “%2”").arg(label).arg(name)); return }
            var msg = !fresh.length ? (paths.length === 1 ? qsTr("Already in “%1”").arg(name)
                                                          : Theme.counted(qsTr("All %n song(s) are already in “%1”", "", paths.length), paths.length).arg(name))
                                    : qsTr("%1 added to “%2” (%3 already there)").arg(label).arg(name).arg(Theme.num(held.length))
            toast.show(msg, 0, qsTr("Add anyway"), function () {
                userLib.addPathsToPlaylist(pid, held)
                toast.show(Theme.counted(qsTr("%n song(s) added again to “%1”", "", held.length), held.length).arg(name))
            })
        }
        function onRemoveFromPlaylistId(pid, name, paths, what) {
            var removed = userLib.removePathsFromPlaylistId(pid, paths)
            if (removed) toast.show(qsTr("%1 removed from “%2”").arg(what || Theme.counted(qsTr("%n song(s)", "", removed), removed)).arg(name), 0, qsTr("Undo"),
                                    function () { userLib.restorePlaylistRemoval() })
        }
        function onSelectionMenu() { if (Selection.domain === "music") trackMenu.showMany(Selection.songPaths(), "") }
        function onToggleNowPlaying() { nowPlaying.toggle() }
        function onOpenHealth() { if (window.featureOn("health")) window.go("health") }
        function onOpenPalette() { commandPalette.show() }
        function onNewSmartPlaylist() { smartEditor.openNew() }
        function onImportPlaylist() { importDialog.open() }
        function onExportPlaylist(kind, name) {
            exportDialog.kind = kind
            exportDialog.selectedFile = StandardPaths.writableLocation(StandardPaths.MusicLocation) + "/"
                                        + (name || qsTr("Playlist")).replace(/[\\/:*?"<>|#%]/g, "-")  // (the format picked adds its ending)
            exportDialog.open()
        }
        function onCopyToFolder(kind, name) { copyDialog.kind = kind; copyDialog.name = name || qsTr("Playlist"); copyDialog.open() }
        function onNotify(message) { toast.show(message) }
        function onOrganizeFiles(albumKeys) { organizeDlg.show(albumKeys) }
        function onMarkLoop() {
            if (!player.canLoop && player.loopA < 0) { if (player.hasTrack) toast.show(qsTr("Only a song with a length, playing on this computer, can loop")); return }
            player.markLoop()
            toast.show(player.loopB >= 0 ? qsTr("Looping %1–%2. Press B again to stop.").arg(Theme.fmtTime(player.loopA)).arg(Theme.fmtTime(player.loopB))
                     : player.loopA >= 0 ? qsTr("Loop starts at %1. Press B where it should end.").arg(Theme.fmtTime(player.loopA))
                     : qsTr("Loop off"))
        }
        function onStopAfterPlaying() {
            // a stop at the end of this song, or not any more (#166): the sleep timer's "end of current track"
            if (!player.hasTrack) return
            var on = !player.sleepAfterTrack
            player.setSleepAfterTrack(on)
            toast.show(on ? qsTr("Stops after this song") : qsTr("Plays on after this song"))
        }
        function onLikePlaying(say) {
            // a song in the library only: a station's or an episode's "song" can't be liked
            if (!player.hasTrack || (player.current.kind || "").length || !window.featureOn("liked")) return
            var was = userLib.isLiked(player.current.path)
            userLib.toggleLike(player.current.path)
            if (say) toast.show(was ? qsTr("Removed from Liked Songs") : qsTr("Added to Liked Songs"))
        }
        function onNotifyAction(message, actionText, action) { toast.show(message, 0, actionText, action) }
        function onBack() { window.goBack() }
        function onRouteGone(kind, id) { window.forgetRoute(kind, id) }
        function onInstallUpdate() { updateDlg.open() }
        function onAlbumMenu(keys, title, artist) {
            // acting on a selected album acts on the whole selection
            if (keys.length === 1 && Selection.count > 1 && Selection.has("album", keys[0])) {
                var albums = Selection.items.filter(function (i) { return i.kind === "album" })
                if (albums.length === Selection.count) { albumMenu.show(albums.map(function (i) { return i.key }), title, artist); return }
                trackMenu.showMany(Selection.songPaths(), "")  // albums and other things: their songs
                return
            }
            albumMenu.show(keys, title, artist)
        }
        function onRemoveAlbums(keys, what) { removeDlg.songs = false; removeDlg.keys = keys; removeDlg.what = what; removeDlg.open() }
        function onTrashAlbums(keys, what) { trashDlg.songs = false; trashDlg.keys = keys; trashDlg.what = what; trashDlg.open() }
        function onRemoveSongs(paths, what) { removeDlg.songs = true; removeDlg.keys = paths; removeDlg.what = what; removeDlg.open() }
        function onTrashSongs(paths, what) {
            trashDlg.songs = true; trashDlg.keys = paths; trashDlg.what = what
            trashDlg.cue = paths.some(p => /\.[A-Za-z0-9]+#\d+$/.test(p))
            trashDlg.open()
        }
    }

    Timer {
        id: searchTimer
        interval: 120
        onTriggered: {
            library.search(searchField.text)
            if (searchField.text.length > 0) {
                window.showSearch()
                if (stack.currentItem) stack.currentItem.query = searchField.text
            } else if (stack.currentItem && stack.currentItem.objectName === "search") {
                stack.pop()  // back to the page the search was typed over
            }
        }
    }

    TrackMenu { id: trackMenu; objectName: "trackMenu" }
    AlbumMenu { id: albumMenu }
    CollectionMenu { id: collectionMenu }
    CommandPalette { id: commandPalette; win: window }

    // Playlist files
    FileDialog {
        id: importDialog
        title: qsTr("Import a playlist")
        nameFilters: [qsTr("Playlists (*.m3u *.m3u8 *.pls *.xspf)"), qsTr("All files (*)")]
        onAccepted: userLib.importPlaylist(selectedFile.toString())
    }
    FileDialog {
        id: exportDialog
        property string kind: "playlist"
        title: qsTr("Export as a playlist file")
        fileMode: FileDialog.SaveFile
        defaultSuffix: ["m3u8", "m3u", "xspf"][Math.max(0, selectedNameFilter.index)] || "m3u8"  // (the format picked)
        nameFilters: [qsTr("M3U8 playlist (*.m3u8)"), qsTr("M3U playlist (*.m3u)"), qsTr("XSPF playlist (*.xspf)")]
        onAccepted: {
            var err = userLib.exportPlaylist(kind, selectedFile.toString())
            toast.show(err.length ? err : qsTr("Playlist saved"))
        }
    }
    // Copy songs to a USB drive, SD card or folder (userLib.copyToFolder)
    FolderDialog {
        id: copyDialog
        objectName: "copyDialog"
        property string kind: "playlist"
        property string name: ""
        title: qsTr("Copy “%1” to a drive or folder").arg(name)
        onAccepted: userLib.copyToFolder(kind, selectedFolder.toString(), name)
    }
    Connections {
        target: userLib
        function onCopied(r) {
            if (r.error) { toast.show(r.error); return }
            var parts = [Theme.counted(qsTr("%n song(s) copied", "", r.copied), r.copied)]
            if (r.skipped) parts.push(Theme.counted(qsTr("%n already there", "", r.skipped), r.skipped))
            if (r.failed) parts.push(Theme.counted(qsTr("%n couldn't be copied", "", r.failed), r.failed))
            if (r.left_out) parts.push(Theme.counted(qsTr("%n left out (on a server, or part of a bigger file)", "", r.left_out), r.left_out))
            toast.show(parts.join(" · "))
        }
    }
    Connections {
        target: userLib
        function onPlayerImported(result) {
            if (result.error) { toast.show(result.error); return }
            toast.show(qsTr("%1: matched %2 of %3 songs · %4 plays, %5 ratings, %6 playlists").arg(result.source)
                       .arg(Theme.num(result.matched)).arg(Theme.num(result.songs)).arg(Theme.num(result.plays))
                       .arg(Theme.num(result.ratings)).arg(Theme.num(result.playlists)))
        }
        function onPlaylistImported(result) {
            if (result.error) { toast.show(result.error); return }
            if (result.id < 0) { toast.show(qsTr("None of those songs are in your library")); return }
            toast.show(Theme.counted(qsTr("Imported “%1”: %n song(s)", "", result.added), result.added).arg(result.name)
                       + (result.missing ? qsTr(", %1 not found in your library").arg(Theme.num(result.missing)) : ""))
            window.openPlaylist(result.id, result.name)
        }
    }

    // Acts on whatever's selected (Ctrl/Shift+click, dragging, Ctrl+A), from any page: a selection lasts while you browse
    SelectionBar {
        id: selectionBar
        z: 59
        // over the page area (right of the sidebar), never wider than it
        maxWidth: stack.width - 24
        covered: nowPlaying.open
        x: sidebar.width + (stack.width - width) / 2
        anchors { bottom: parent.bottom; bottomMargin: 112 }
        onEditTags: function (paths) { tagEditor.editTracks(paths) }
        onRemoveFromPlaylist: function (paths) { trackMenu.removePathsFromPlaylist(paths) }
    }
    // With "Keep what's selected" off, a selection belongs to its page
    Connections { target: stack; function onCurrentItemChanged() { if (shell.ui.keepSelection === "false") Selection.clear() } }
    onSectionChanged: if (shell.ui.keepSelection === "false") Selection.clear()
    // "Ask each time" for songs a playlist already has (Settings → Library → Playlists and selecting)
    ConfirmDialog {
        id: dupDlg
        objectName: "duplicatesDialog"
        property int pid: -1
        property string name: ""
        property var paths: []
        property var held: []
        readonly property int fresh: paths.length - held.length
        function ask(p, n, all, h, w) { pid = p; name = n; paths = all; held = h; what = w; again.checked = fresh === 0; open() }
        title: held.length === 1 && paths.length === 1 ? qsTr("Already in “%1”").arg(name)
                                                       : Theme.counted(qsTr("%n of these are already in “%1”", "", held.length), held.length).arg(name)
        body: fresh === 0 ? qsTr("Add it again?", "", paths.length)
                          : Theme.counted(qsTr("%n song(s) new to it.", "", fresh), fresh)
        confirmText: again.checked ? (fresh === 0 ? qsTr("Add again") : qsTr("Add all %1").arg(Theme.num(paths.length))) : qsTr("Add the %1 new").arg(Theme.num(fresh))
        StyledCheck {
            id: again
            visible: dupDlg.fresh > 0
            text: Theme.counted(qsTr("Also add the %n that are already there", "", dupDlg.held.length), dupDlg.held.length)
        }
        onAccepted: {
            var add = again.checked ? paths : paths.filter(function (p) { return held.indexOf(p) < 0 })
            if (!add.length) return
            userLib.addPathsToPlaylist(pid, add)
            toast.show(Theme.counted(qsTr("%n song(s) added to “%1”", "", add.length), add.length).arg(name))
        }
    }
    Shortcut {
        sequence: "Escape"
        enabled: Selection.count > 0 && !nowPlaying.open && !PickDrag.carrying
        onActivated: selectionBar.clearWithUndo()
    }
    // A queue entry's place changes with the queue: a selection of them would point at other songs
    Connections { target: player.queueModel; function onModelReset() { Selection.dropKind("queue") } function onRowsRemoved() { Selection.dropKind("queue") } function onRowsInserted() { Selection.dropKind("queue") } function onRowsMoved() { Selection.dropKind("queue") } }
    // Ctrl+A on a page with one main list (not while typing, and not where a focused row has its own)
    Shortcut {
        sequence: StandardKey.SelectAll
        enabled: !window.typing && !nowPlaying.open && !!stack.currentItem && typeof stack.currentItem.selectAll === "function"
        onActivated: stack.currentItem.selectAll()
    }

    // What a drag from a selected item carries: a label under the pointer. Dropped on a playlist in the sidebar or
    // on the queue, it adds every song of the selection there (see PickDrag).
    Rectangle {
        id: carried
        objectName: "selectionCarried"
        z: 200
        visible: PickDrag.carrying
        x: PickDrag.sceneX + 14
        y: PickDrag.sceneY + 10
        width: carriedText.implicitWidth + 24
        height: 32
        radius: Theme.round(16)
        color: Theme.accent
        Drag.active: PickDrag.carrying
        Drag.keys: ["hallucinate/selection"]
        Drag.hotSpot.x: -14
        Drag.hotSpot.y: -10
        Text {
            id: carriedText
            textFormat: Text.PlainText
            anchors.centerIn: parent
            text: Selection.summary(false)
            color: Theme.onAccent
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSize(12)
            font.weight: Font.DemiBold
        }
    }
    // Escape on the search results (nothing selected, not typing in a field) leaves the search, like Back
    Shortcut {
        sequence: "Escape"
        enabled: !!(stack.currentItem && stack.currentItem.objectName === "search") && Selection.count === 0
                 && !nowPlaying.open && !window.typing
        onActivated: searchField.text = ""
    }

    // Pairing with another computer running Hallucinate, for handing over what's playing: its address (filled in
    // when it was found on the network) and the code it shows in Settings → Remote & web → Pair a device
    ConfirmDialog {
        id: pairComputerDlg
        objectName: "pairComputerDialog"
        property string name: ""
        title: name.length ? qsTr("Pair with %1").arg(name) : qsTr("Pair with another computer")
        confirmText: qsTr("Pair")
        body: qsTr("On the other computer, open Settings → Remote & web, let other devices on your network connect, and choose Pair a device. Type the code it shows here.")
        TextField {
            id: pairHost
            objectName: "pairHost"
            width: parent.width
            visible: !pairComputerDlg.name.length
            placeholderText: qsTr("Its address on your network, like 192.168.1.20:8483")
            Accessible.name: qsTr("Address")
            color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(14)
        }
        TextField {
            id: pairCode
            objectName: "pairCode"
            width: parent.width
            placeholderText: qsTr("Code")
            Accessible.name: qsTr("Code")
            inputMethodHints: Qt.ImhDigitsOnly
            color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(14)
        }
        property string host: ""
        property int port: 8483
        onAccepted: {
            var h = host, p = port
            if (!name.length) {  // typed: "address" or "address:port"
                var m = pairHost.text.trim().match(/^\[?([0-9a-fA-F.:]+?)\]?(?::(\d{1,5}))?$/)
                if (!m) { toast.show(qsTr("Type the other computer's address on your network (like 192.168.1.20)")); return }
                h = m[1]; p = m[2] ? parseInt(m[2]) : 8483
            }
            handoff.pair(h, p, pairCode.text.trim(), name)
            pairCode.text = ""
        }
    }
    Connections {
        target: Nav
        function onPairComputer(host, port, name) {
            pairComputerDlg.host = host; pairComputerDlg.port = port; pairComputerDlg.name = name
            pairHost.text = ""; pairCode.text = ""
            pairComputerDlg.open(); pairCode.forceActiveFocus()
        }
    }
    ConfirmDialog {
        id: removeFolderDlg
        objectName: "removeFolderDialog"
        property string path: ""
        title: qsTr("Remove this music folder?")
        confirmText: qsTr("Remove")
        body: qsTr("“%1” and the songs in it leave the library. The files stay on your disk; add the folder again to bring them back (a full rescan). If it's on a drive that's only unplugged, plug it back in instead.").arg(path)
        onAccepted: library.removeFolder(path)
    }
    Connections {
        target: Nav
        function onRemoveFolder(path) { removeFolderDlg.path = path; removeFolderDlg.open() }
    }

    // Removing albums: from the library only (files stay; Settings → Library brings them back), or to the trash
    ConfirmDialog {
        id: removeDlg
        objectName: "removeAlbumsDialog"
        title: qsTr("Remove from the library?")
        confirmText: qsTr("Remove")
        body: qsTr("%1: the music stays on your disk; Hallucinate just stops showing it, and rescans leave it out. Settings → Library can bring it back. Plays, likes and playlists are kept.").arg(what)
        property bool songs: false  // keys are song paths rather than album keys
        onAccepted: {
            if (songs) library.removeSongs(keys)
            else library.removeAlbums(keys)
            Selection.clear()
        }
    }
    ConfirmDialog {
        id: trashDlg
        objectName: "trashAlbumsDialog"
        title: qsTr("Move to the trash?")
        confirmText: qsTr("Move to trash")
        destructive: true
        body: qsTr("%1: the music files go to your system's trash, where you can restore them from. A folder left with only covers or logs goes too; anything else in it stays.").arg(what)
              + (cue ? qsTr(" Songs from a CUE sheet share one audio file with the rest of their album, so that whole file goes.") : "")
        property bool songs: false
        property bool cue: false  // a CUE sheet's songs share one file: trashing one trashes the whole sheet's audio
        onAccepted: {
            if (songs) library.trashSongs(keys)
            else library.trashAlbums(keys)
            Selection.clear()
        }
    }
    Connections {
        target: library
        function onAlbumsRemoved(r) {
            var n = r.albums > 0 ? Theme.counted(qsTr("%n album(s)", "", r.albums), r.albums)
                                 : Theme.counted(qsTr("%n song(s)", "", r.songs), r.songs)
            if (r.kind === "merged") {
                var m = Theme.counted(qsTr("Merged %n duplicate(s) into the copies kept", "", r.merged), r.merged)
                if (r.trashed) m += " · " + Theme.counted(qsTr("%n file(s) moved to the trash", "", r.trashed), r.trashed)
                if (r.failed) m += " · " + Theme.counted(qsTr("%n file(s) couldn't be moved", "", r.failed), r.failed)
                toast.show(m)
                return
            }
            if (r.kind === "hidden") toast.show(qsTr("%1 removed from the library").arg(n), 0, qsTr("Undo"),
                                                function () { library.unhidePaths(r.paths || []) })
            else if (r.failed && !r.songs) toast.show(qsTr("Couldn't move the files to the trash"))
            else toast.show(r.failed ? Theme.counted(qsTr("%1 moved to the trash (%n file(s) couldn't be moved)", "", r.failed), r.failed).arg(n)
                                     : qsTr("%1 moved to the trash").arg(n))
            if (r.songs > 0 && stack.currentItem && r.keys.indexOf(stack.currentItem.albumKey) >= 0) {
                window.goBack()  // its page is gone, so it can't be gone forward to either
                window.forwardRoutes = window.forwardRoutes.slice(0, -1)
            }
        }
    }

    // Fixes found while Library health isn't showing (a song's Identify by sound): the summary, then the review
    FixReview { id: globalFixReview; objectName: "globalFixReview" }
    Connections {
        target: metaEditor
        function onFixesFinished(text) {
            if (stack.currentItem && stack.currentItem.objectName === "health") return  // (it shows its own)
            if (metaEditor.fixKind !== "identify") return
            toast.show(text)
            if (metaEditor.fixProposals.length) globalFixReview.open()
        }
    }
    Connections {
        target: replayGain
        function onWritten(n, failed) {
            if (!n && !failed) return
            toast.show(Theme.counted(qsTr("Loudness saved into %n file(s)", "", n), n)
                       + (failed ? " · " + Theme.counted(qsTr("%n couldn't be changed (read-only, or a kind of file that can't hold it)", "", failed), failed) : ""))
        }
    }
    Connections {
        target: player
        function onResumedAt(ms) { toast.show(qsTr("Picking up where you left off, at %1").arg(Theme.fmtTime(ms)), 0, qsTr("Start over"), function () { player.seek(0) }) }
    }
    Connections {
        target: typeof alarm !== "undefined" ? alarm : null
        ignoreUnknownSignals: true
        function onRang(name) { toast.show(name ? qsTr("Good morning: playing %1").arg(name) : qsTr("Good morning")) }
        function onMissed(when) { var d = new Date(when); toast.show(qsTr("Missed alarm at %1: the computer was asleep").arg(Qt.locale().toString(d, Qt.locale().timeFormat(Locale.ShortFormat))), 60000, qsTr("OK"), function () {}) }
        function onFailed() { toast.show(qsTr("The alarm went off, but there was nothing to play: choose a playlist with songs in it (Settings → Playback)")) }
    }
    Connections {
        target: typeof listenbrainz !== "undefined" ? listenbrainz : null
        ignoreUnknownSignals: true
        function onPlaylistSendingChanged() { if (listenbrainz.playlistSending) toast.show(qsTr("Sending the playlist to ListenBrainz…")) }
        function onPlaylistSent(url, sent, skipped, error) {
            if (error) { toast.show(skipped ? error + " " + Theme.counted(qsTr("(%n song(s) not found there)", "", skipped), skipped) : error); return }
            var text = Theme.counted(qsTr("Sent %n song(s) to ListenBrainz, as a private playlist", "", sent), sent)
            if (skipped) text += " " + Theme.counted(qsTr("(%n song(s) not found there)", "", skipped), skipped)
            toast.show(text, 0, qsTr("Open"), function () { Qt.openUrlExternally(url) })
        }
    }
    Connections {
        target: userLib
        function onLovesMatched(n, source) {
            if (source === "listenbrainz")
                toast.show(n ? Theme.counted(qsTr("Liked %n song(s) you'd loved on ListenBrainz", "", n), n) : qsTr("No new songs to like from your ListenBrainz loves"))
            else
                toast.show(n ? Theme.counted(qsTr("Liked %n song(s) you'd loved on Last.fm", "", n), n) : qsTr("No new songs to like from your Last.fm loves"))
        }
    }
    Connections {
        target: serverCopies
        function onMessage(text) { toast.show(text) }
    }
    Connections {
        target: stations
        function onUndoable(text) { toast.show(text, 0, qsTr("Undo"), function () { stations.undo() }) }
    }
    Connections {
        target: podcasts
        function onUndoable(text) { toast.show(text, 0, qsTr("Undo"), function () { podcasts.undo() }) }
    }
    // A short message at the bottom of the window
    Rectangle {
        id: toast
        objectName: "toast"
        Bevel {}
        property string message: ""
        property string actionText: ""
        property var action: null
        // `actionText` and `action` (a function) add a button, such as Undo; the toast then stays a little longer
        function show(text, ms, actionText, action) {
            message = text
            toast.actionText = action ? (actionText || qsTr("Undo")) : ""
            toast.action = action || null
            opacity = 1
            toastTimer.interval = ms || (action ? 8000 : 4500)
            toastTimer.restart()
        }
        z: 60
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: Selection.count > 0 ? 176 : 118 }
        width: toastText.width + 36 + (toastAction.visible ? toastAction.width + 14 : 0)
        height: Math.max(40, toastText.height + 22)
        radius: Theme.round(20)
        color: Theme.glassStrong
        border.width: 1
        border.color: Theme.strokeHi
        opacity: 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        Text {
            textFormat: Text.PlainText
            id: toastAction
            objectName: "toastAction"
            visible: toast.actionText.length > 0
            anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter }
            text: toast.actionText
            color: actionMouse.containsMouse ? Theme.accentHi : Theme.accent
            font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13); font.weight: Font.Bold
            LinkArea {
                id: actionMouse
                name: toast.actionText
                hoverEnabled: true
                onClicked: { var f = toast.action; toast.action = null; toast.actionText = ""; toast.opacity = 0; if (f) f() }
            }
        }
        Text {
            textFormat: Text.PlainText
            id: toastText
            anchors.centerIn: toastAction.visible ? undefined : parent
            x: toastAction.visible ? 18 : (parent.width - width) / 2
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, Math.max(200, window.width - 260))  // long messages wrap
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            text: toast.message
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSize(13)
        }
        Timer { id: toastTimer; interval: 4500; onTriggered: toast.opacity = 0 }
    }
    // Safe start (the last start-up never finished): say so, with the way back
    Timer {
        interval: 1500
        running: shell.safeMode
        onTriggered: toast.show(qsTr("Safe start: Hallucinate closed while starting last time, so the visualizer and moving effects are off for now. Next start is a normal one."), 20000, qsTr("Turn them back on"),
                                function () { shell.leaveSafeMode() })
    }
    // e.g. a damaged library database that was restored from its backup at start-up
    Timer { interval: 800; running: shell.startupNotice.length > 0; onTriggered: toast.show(shell.startupNotice, 15000) }
    // once, to someone connected to ListenBrainz before liking a song loved it there too (2.7)
    Timer {
        interval: 6000
        running: listenbrainz.lovesNotice && shell.features.liked !== false && !whatsNewDlg.opened && !crashDlg.opened
        onTriggered: {
            listenbrainz.lovesNoticeShown()
            toast.show(qsTr("Liking a song now loves it on ListenBrainz too, and unliking takes the love back (Settings → Scrobbling & sharing)."),
                       20000, qsTr("Turn off"), function () { listenbrainz.setSyncLoves(false) })
        }
    }
    // The previous run crashed or hit an error: offer its report once, for a bug report
    ConfirmDialog {
        id: crashDlg
        objectName: "crashDialog"
        readonly property bool froze: !shell.lastRunCrashed && shell.crashReport.indexOf("Stopped responding:") === 0
        title: shell.lastRunCrashed ? qsTr("Hallucinate closed unexpectedly")
               : froze ? qsTr("Hallucinate stopped responding") : qsTr("Hallucinate ran into an error")
        confirmText: qsTr("Copy report")
        body: (shell.lastRunCrashed ? qsTr("Last time, Hallucinate closed unexpectedly.")
               : froze ? qsTr("Last time, Hallucinate's window stopped responding for a while.")
               : qsTr("Last time, Hallucinate hit an error it couldn't handle."))
              + " " + qsTr("A report of what happened is ready: paste it into a bug report so it can be fixed. It describes your setup and the error, without file paths, names or anything from your library.")
        Component.onCompleted: { var b = standardButton(Dialog.Cancel); if (b) b.text = qsTr("Not now") }
        onAccepted: { shell.copyCrashReport(); toast.show(qsTr("Report copied — paste it into a bug report"), 6000) }
        onRejected: shell.dismissCrashReport()
    }
    Timer { interval: 900; running: shell.crashReport.length > 0 && !crashDlg.opened; onTriggered: crashDlg.open() }
    // Once after an update: what's new in this version
    Dialog {
        id: whatsNewDlg
        objectName: "whatsNewDialog"
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(520, window.width - 40)
        modal: true
        title: qsTr("New in Hallucinate %1").arg(shell.appVersion)
        standardButtons: Dialog.Ok
        onClosed: shell.dismissWhatsNew()
        Flickable {
            WheelScroll {}  // the mouse wheel: even notches, hi-res wheels too
            implicitHeight: Math.min(whatsNewCol.height, window.height - 200)
            width: whatsNewDlg.availableWidth
            contentHeight: whatsNewCol.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            Column {
                id: whatsNewCol
                width: whatsNewDlg.availableWidth - 10
                spacing: 10
                Repeater {
                    model: shell.whatsNew
                    Row {
                        required property string modelData
                        width: parent.width
                        spacing: 10
                        Rectangle { width: 6; height: 6; radius: 3; color: Theme.accent; y: 7 }
                        Text {
                            textFormat: Text.PlainText
                            width: parent.width - 16
                            wrapMode: Text.WordWrap
                            text: modelData
                            color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13)
                        }
                    }
                }
                Text {
                    textFormat: Text.PlainText
                    text: qsTr("Everything that changed")
                    color: Theme.accent; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13); font.weight: Font.DemiBold
                    LinkArea { onClicked: Qt.openUrlExternally("https://github.com/Phosphene-dev/Hallucinate/releases") }
                }
            }
        }
    }
    Timer {
        interval: 1200
        running: shell.whatsNew.length > 0 && !crashDlg.opened && shell.crashReport.length === 0
        onTriggered: whatsNewDlg.open()
    }
    SmartPlaylistEditor {
        id: smartEditor
        onSaved: function (id, name) { window.openSmartPlaylist(id, name) }
    }
    TagEditor { id: tagEditor; objectName: "tagEditor" }
    OrganizeDialog { id: organizeDlg }
    NameTagsDialog { id: nameTagsDlg }
    Connections {
        target: metaEditor
        function onOrganizeFinished(text) {
            toast.show(text)
            if (organizeDlg.opened) organizeDlg.preview()  // (what's left to do, if anything)
        }
    }
    MiniPlayer {}
    SpectrumWindow { id: spectrumWindow }
    onClosing: function (close) {
        var result = shell.handleClose()
        close.accepted = result === "quit"
        if (result === "ask") closeDlg.open()
    }
    // Asked on close until a choice is remembered (Settings → Desktop changes it later)
    Dialog {
        id: closeDlg
        objectName: "closeDialog"
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 440
        modal: true
        title: qsTr("Close Hallucinate?")
        function choose(action) {
            if (rememberClose.checked) shell.setCloseAction(action)
            closeDlg.close()
            shell.closeWith(action)
        }
        Column {
            width: closeDlg.availableWidth
            spacing: 14
            Text {
                textFormat: Text.PlainText
                width: parent.width
                wrapMode: Text.WordWrap
                text: (shell.canMinimize ? qsTr("Quit, minimize, or keep the music going in the background?")
                                         : qsTr("Quit, or keep the music going in the background?"))
                      + (shell.trayAvailable && shell.trayEnabled
                         ? qsTr(" In the background it waits in the tray.")
                         : qsTr(" To bring the window back, open Hallucinate again."))
                color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13)
            }
            StyledCheck { id: rememberClose; text: qsTr("Remember my choice"); checked: false }
            Flow {
                width: parent.width
                spacing: 8
                PillButton { objectName: "closeQuit"; text: qsTr("Quit"); primary: true; onClicked: closeDlg.choose("quit") }
                PillButton { objectName: "closeMinimize"; visible: shell.canMinimize; text: qsTr("Minimize"); onClicked: closeDlg.choose("minimize") }
                PillButton {
                    objectName: "closeTray"
                    text: qsTr("Keep playing in the background")
                    onClicked: closeDlg.choose("tray")
                }
                PillButton { text: qsTr("Cancel"); onClicked: closeDlg.close() }
            }
        }
        onOpened: rememberClose.checked = false
    }
    Dialog {
        id: createDlg
        objectName: "createPlaylistDialog"
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        title: qsTr("New playlist")
        standardButtons: Dialog.Ok | Dialog.Cancel
        property var paths: []  // songs to start it with (Now Playing's "Add to playlist"); none: open it, empty
        onOpened: { createField.text = ""; createField.forceActiveFocus() }
        onClosed: paths = []
        onAccepted: {
            var name = createField.text.trim()
            if (!name.length) return
            if (paths.length) {
                userLib.addPathsToNewPlaylist(name, paths)
                toast.show((paths.length === 1 ? qsTr("Added to “%1”") : Theme.counted(qsTr("%n song(s) added to “%1”", "", paths.length), paths.length)).arg(name))
            } else window.openPlaylist(userLib.createPlaylist(name), name)
        }
        TextField {
            id: createField; objectName: "createPlaylistName"; implicitWidth: 280; placeholderText: qsTr("Playlist name"); selectByMouse: true
            onAccepted: if (text.trim().length) createDlg.accept()  // no nameless playlists
            onTextChanged: { var b = createDlg.standardButton(Dialog.Ok); if (b) b.enabled = text.trim().length > 0 }
            onVisibleChanged: if (visible) { var b = createDlg.standardButton(Dialog.Ok); if (b) b.enabled = text.trim().length > 0 }
        }
    }

    Dialog {
        id: updateDlg
        objectName: "updateDialog"
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 420
        modal: true
        title: qsTr("Update to Hallucinate %1?").arg(Theme.plain(shell.updates.latestVersion))
        standardButtons: Dialog.Ok | Dialog.Cancel
        Component.onCompleted: { var b = standardButton(Dialog.Ok); if (b) b.text = qsTr("Update now") }
        onAccepted: shell.updates.installNow()
        Text {
            textFormat: Text.PlainText
            width: updateDlg.availableWidth
            wrapMode: Text.WordWrap
            text: qsTr("Hallucinate downloads the new version from GitHub, checks it against the release's checksum, then closes and reopens to finish. Your library, playlists and settings stay as they are.")
                  + (Qt.platform.os === "windows" ? qsTr(" Windows may ask for permission to install.") : "")
            color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13)
        }
    }

    // Drop audio files or folders anywhere to play them (the queue panel, above it, appends instead)
    DropArea {
        id: dropArea
        anchors.fill: parent
        keys: ["text/uri-list"]
        onDropped: function (drop) {
            if (!drop.hasUrls) return
            library.playDropped(drop.urls, false)
            drop.acceptProposedAction()
        }
    }

    Ambience {
        objectName: "ambience"
        anchors.fill: parent
        z: -1
        animated: shell.ambientMotion && !shell.reduceMotion && window.active && !nowPlaying.covering && !Theme.retro
                  && (!shell.ambientOnlyPlaying || player.playing)
        visible: !nowPlaying.covering && !Theme.retro  // a retro theme is flat, like the desktops it remembers
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        visible: !nowPlaying.covering  // nothing to draw under Now Playing

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            Sidebar {
                id: sidebar
                // too narrow for the full sidebar and a page of at least 520 beside it (and the queue or lyrics)
                squeezed: window.width - (window.queueOpen || window.lyricsOpen ? 340 : 0) < 236 + 520
                Layout.preferredWidth: width
                Layout.fillHeight: true
                section: window.section
                atRoot: stack.depth <= 1
                onNavigate: id => window.go(id)
                onOpenPlaylist: (id, name) => window.openPlaylist(id, name)
                onOpenSmartPlaylist: (id, name) => window.openSmartPlaylist(id, name)
                onNewPlaylist: window.newPlaylist()
                onNewSmartPlaylist: smartEditor.openNew()
                onRearrange: { window.go("settings"); Qt.callLater(function () { var p = stack.currentItem; if (p && p.jumpToSidebar) p.jumpToSidebar() }) }
            }

            // Content
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0

                Item {
                    id: topRow
                    Layout.fillWidth: true
                    Layout.preferredHeight: 68
                    TitleDrag { anchors.fill: parent }  // the empty part of the row moves the window
                    // room for the window's buttons when they're on the left
                    readonly property real leftButtons: windowControls.visible && shell.titleBarSide === "left" ? windowControls.width + 14 : 0
                    IconButton {
                        id: backBtn
                        anchors { left: parent.left; leftMargin: 18 + topRow.leftButtons; verticalCenter: parent.verticalCenter }
                        icon: "back"
                        visible: window.backRoutes.length > 0 || (stack.currentItem && stack.currentItem.objectName === "search")
                        tip: qsTr("Back (Alt+Left)")
                        onClicked: Nav.back()
                    }
                    TextField {
                        id: searchField
                        objectName: "searchField"
                        anchors { left: backBtn.visible ? backBtn.right : parent.left; leftMargin: backBtn.visible ? 8 : 24 + topRow.leftButtons; verticalCenter: parent.verticalCenter }
                        width: Math.min(520, parent.width - 120 - (windowControls.visible ? windowControls.width + 16 : 0))
                        height: 42
                        placeholderText: qsTr("Search   ( / )        Ctrl+K  commands & pages")
                        placeholderTextColor: Theme.textDim
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSize(14)
                        leftPadding: 44
                        rightPadding: 14
                        selectByMouse: true
                        background: Rectangle {
                            Bevel { sunken: true }
                            radius: Theme.round(height / 2)
                            color: searchField.activeFocus ? Theme.glassStrong : Theme.glass
                            border.width: 1
                            border.color: searchField.activeFocus ? Theme.strokeHi : Theme.stroke
                            Behavior on border.color { ColorAnimation { duration: 160 } }
                            Icon { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; name: "search"; color: searchField.activeFocus ? Theme.accentHi : Theme.textDim }
                        }
                        onTextChanged: searchTimer.restart()
                        Keys.onEscapePressed: { text = ""; focus = false; window.contentItem.forceActiveFocus() }
                        Keys.onReturnPressed: if (stack.currentItem && stack.currentItem.objectName === "search") window.contentItem.forceActiveFocus()
                    }
                    WindowControls {
                        id: windowControls
                        objectName: "windowControls"
                        x: shell.titleBarSide === "left" ? 16 : parent.width - width - 16
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 0
                    StackView {
                        id: stack
                        objectName: "pageStack"
                        onCurrentItemChanged: { restoreScroll.tries = 0; restoreScroll.placed = -1; restoreScroll.restart() }
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        // Pages dissolve in with a slight rise: soft, not a hard cut
                        pushEnter: Theme.reduceMotion ? null : fadeIn
                        pushExit: Theme.reduceMotion ? null : fadeOut
                        Transition {
                            id: fadeIn
                            ParallelAnimation {
                                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 220; easing.type: Easing.OutCubic }
                                NumberAnimation { property: "y"; from: 14; to: 0; duration: 260; easing.type: Easing.OutCubic }
                            }
                        }
                        Transition { id: fadeOut; NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 120 } }
                        popEnter: pushEnter
                        popExit: pushExit
                        replaceEnter: pushEnter
                        replaceExit: pushExit
                    }
                    QueuePanel {
                        Layout.preferredWidth: window.queueOpen ? Math.min(330, Math.max(240, window.width * 0.4)) : 0
                        Layout.fillHeight: true
                        Layout.rightMargin: 10
                        Layout.bottomMargin: 4
                        visible: window.queueOpen
                    }
                    LyricsPanel {
                        Layout.preferredWidth: window.lyricsOpen ? Math.min(350, Math.max(240, window.width * 0.4)) : 0
                        Layout.fillHeight: true
                        Layout.rightMargin: 10
                        Layout.bottomMargin: 4
                        visible: window.lyricsOpen
                    }
                }
            }
        }

        NowPlayingBar {
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.playerHeight
            Layout.margins: 10
            Layout.topMargin: 6
            queueOpen: window.queueOpen
            lyricsOpen: window.lyricsOpen
            onToggleQueue: { window.queueOpen = !window.queueOpen; if (window.queueOpen) window.lyricsOpen = false }
            onToggleLyrics: { window.lyricsOpen = !window.lyricsOpen; if (window.lyricsOpen) window.queueOpen = false }
        }
    }

    // Keyboard shortcuts (disabled while typing in the search box)
    // Any text field with the focus (the search, a page's filter, a dialog's field): the window's single-key
    // shortcuts (Space, arrows, letters) stand aside so the keys reach it.
    // The first-run welcome counts too: while it's open, its own buttons and fields have the keys.
    // (any text field you're typing in, not only search: the terminal's prompt, a tag editor, the accent's hex)
    readonly property bool typing: welcomeView.open || searchField.activeFocus
                                   || (!!window.activeFocusItem && window.activeFocusItem.cursorPosition !== undefined
                                       && !window.activeFocusItem.readOnly)
        || (window.activeFocusItem !== null && window.activeFocusItem.cursorPosition !== undefined)
    // A focused Qt control (a checkbox, a combo box, a dialog's buttons) presses itself with Space
    readonly property bool onControl: window.activeFocusItem !== null && window.activeFocusItem.down !== undefined
    Shortcut { sequence: "Space"; enabled: !window.typing && !window.onControl; onActivated: player.toggle() }
    Shortcut { sequence: "Left"; enabled: !window.typing; onActivated: player.seekBy(-5000) }
    Shortcut { sequence: "Right"; enabled: !window.typing; onActivated: player.seekBy(5000) }
    Shortcut { sequence: "Up"; enabled: !window.typing; onActivated: player.nudgeVolume(1) }
    Shortcut { sequence: "Down"; enabled: !window.typing; onActivated: player.nudgeVolume(-1) }
    // M mutes, and M again brings back the volume it had (the same remembered volume as the bar's button)
    Shortcut { sequence: "M"; enabled: !window.typing; onActivated: player.toggleMute() }
    Shortcut { sequence: "N"; enabled: !window.typing; onActivated: player.next() }
    Shortcut { sequence: "P"; enabled: !window.typing; onActivated: player.previous() }
    Shortcut { sequence: "S"; enabled: !window.typing; onActivated: player.toggleShuffle() }
    Shortcut { sequence: "R"; enabled: !window.typing; onActivated: player.cycleRepeat() }
    Shortcut { sequence: "H"; enabled: !window.typing; onActivated: Nav.likePlaying(true) }  // (a heart)
    Shortcut { sequence: "E"; enabled: !window.typing; onActivated: Nav.stopAfterPlaying() }  // (the end of this song)
    Shortcut { sequence: "B"; enabled: !window.typing; onActivated: Nav.markLoop() }  // (A-B loop)
    Shortcut { sequence: "Q"; enabled: !window.typing; onActivated: { window.queueOpen = !window.queueOpen; if (window.queueOpen) window.lyricsOpen = false } }
    Shortcut { sequence: "Ctrl+M"; enabled: !welcomeView.open; onActivated: shell.toggleMini() }
    Shortcut {
        sequence: "Ctrl+Z"
        enabled: !window.typing && player.canUndoQueue
        onActivated: { var what = player.undoQueue(); if (what) toast.show(qsTr("Undone: %1").arg(what)) }
    }
    Repeater {
        model: 6  // Ctrl+1…5 rates the playing song, Ctrl+0 clears it
        Item {
            required property int index
            Shortcut {
                sequence: "Ctrl+" + index
                enabled: !welcomeView.open && player.hasTrack && !(player.current.kind || "").length  // stations and episodes have no rating
                onActivated: userLib.setRating(player.current.path, index === 0 ? userLib.rating(player.current.path) : index)
            }
        }
    }
    Shortcut { sequence: "F"; enabled: !window.typing; onActivated: nowPlaying.toggle() }
    Shortcut { sequence: "Escape"; enabled: nowPlaying.open; onActivated: nowPlaying.open = false }
    Shortcut { sequence: "F11"; enabled: !welcomeView.open; onActivated: nowPlaying.toggleFullScreen() }
    Shortcut {
        sequence: "L"; enabled: !window.typing && window.featureOn("lyrics")
        onActivated: {
            if (nowPlaying.open) { nowPlaying.lyricsMode = !nowPlaying.lyricsMode; return }
            window.lyricsOpen = !window.lyricsOpen; if (window.lyricsOpen) window.queueOpen = false
        }
    }
    Shortcut { sequence: "Alt+Left"; enabled: !welcomeView.open; onActivated: Nav.back() }
    Shortcut { sequence: "Alt+Right"; enabled: !welcomeView.open; onActivated: window.goForward() }
    // The mouse's back and forward side buttons, anywhere in the window; other buttons pass straight through
    MouseArea {
        anchors.fill: parent
        z: 1000
        acceptedButtons: Qt.BackButton | Qt.ForwardButton
        Accessible.role: Accessible.Pane
        Accessible.name: "Hallucinate"  // i18n: keep
        onClicked: function (mouse) { mouse.button === Qt.BackButton ? Nav.back() : window.goForward() }
    }
    Shortcut { sequences: ["Ctrl+K", "Ctrl+P"]; /* i18n: keep */ enabled: !welcomeView.open; onActivated: commandPalette.opened ? commandPalette.close() : commandPalette.show() }
    Shortcut {
        sequences: ["/", "Ctrl+F"]  // i18n: keep
        enabled: !window.typing
        onActivated: {
            // on Settings, its own search: finding a setting, not music
            if (stack.currentItem && stack.currentItem.objectName === "settings") stack.currentItem.focusSearch()
            else { searchField.forceActiveFocus(); searchField.selectAll() }
        }
    }
    Shortcut { sequence: "Ctrl+Q"; onActivated: Qt.quit() }

    NowPlayingView { id: nowPlaying; anchors.fill: parent }
    // Middle-click autoscroll (#165): a middle click that nothing under it took (it's on the window itself, so
    // the volume button's middle click still mutes) starts it on the list or page under the pointer
    TapHandler {
        acceptedButtons: Qt.MiddleButton
        enabled: shell.ui.middleAutoscroll !== "0" && !autoScroll.active  // i18n: keep
        onTapped: function (point) {
            var pos = point.scenePosition
            autoScroll.start(autoScroll.scrollableAt(window.contentItem, pos.x, pos.y), pos.x, pos.y)
        }
    }
    AutoScroll { id: autoScroll; anchors.fill: parent }
    Welcome { id: welcomeView; anchors.fill: parent; onFinished: { window.go("home"); window.contentItem.forceActiveFocus() } }

    Rectangle {
        anchors.fill: parent
        visible: dropArea.containsDrag
        color: Qt.rgba(Theme.bg.r, Theme.bg.g, Theme.bg.b, 0.8)
        border.color: Theme.accent
        border.width: 3
        Text {
            textFormat: Text.PlainText
            anchors.centerIn: parent
            text: qsTr("Drop to play")
            color: Theme.text; font.family: Theme.displayFamily; font.pixelSize: (Theme.fontSize(21)) * Theme.displayScale; font.weight: Font.DemiBold
        }
    }

    // A neon theme's scanlines, glitches and HUD corners over everything (nothing at all in any other theme)
    Loader {
        anchors.fill: parent
        z: 900
        active: Theme.neon
        sourceComponent: NeonOverlay {}
    }

    Component.onCompleted: {
        PickDrag.dropAt = function () { carried.Drag.drop() }  // (see the carried label)
        loadScroll()
        window.contentItem.layer.effect = cornerEffect  // the rounded corners' mask (below)
        window.contentItem.layer.enabled = Qt.binding(function () { return window.cornerRadius > 0 })
        go(shell.openingPage())
        // an AppImage nothing has added to the app launcher: docks can't show its icon (once; Settings → Desktop)
        if (!welcomeView.open && shell.offerLauncher())
            toast.show(qsTr("Add Hallucinate to your app launcher? Docks and taskbars need it for its icon."), 15000,
                       qsTr("Add"), function () { toast.show(shell.addToLauncher()) })
    }
    WindowEdges {}  // resizing by the edges when the title bar is built in (no system frame)

    // What's in the window is cut to the rounded corners (only while they're rounded: a mask costs a little)
    Rectangle {
        id: cornerMask
        parent: window.contentItem.parent
        width: window.width; height: window.height
        radius: window.cornerRadius
        antialiasing: true
        visible: false
        layer.enabled: window.cornerRadius > 0
        layer.smooth: true
        // twice the size, its edge fading over the threshold: smooth corners, not stair steps (as in RoundClip)
        layer.textureSize: Qt.size(Math.ceil(width * 2 * Screen.devicePixelRatio), Math.ceil(height * 2 * Screen.devicePixelRatio))
    }
    Component {
        id: cornerEffect
        MultiEffect { maskEnabled: true; maskSource: cornerMask; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }
    }
}
