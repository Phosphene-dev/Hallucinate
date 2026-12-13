import QtQuick
import QtQuick.Controls
import "."

Rectangle {
    id: panel
    color: Theme.glass
    Bevel {}
    radius: Theme.round(24)
    border.width: 1
    border.color: Theme.stroke
    clip: true

    Row {
        id: head
        x: 18; y: 16
        spacing: 12
        Text { text: qsTr("Queue"); color: Theme.text; font.family: Theme.displayFamily; font.pixelSize: (Theme.fontSize(15)) * Theme.displayScale; font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter; textFormat: Text.PlainText }
        Text {
            objectName: "queueSummary"
            // how many, and how long until the queue runs out (the rest of this song and all those to come)
            readonly property real leftSeconds: player.upcomingSeconds
                + (player.hasTrack && player.current.kind !== "station" ? Math.max(0, player.duration - player.position) / 1000 : 0)
            text: Theme.counted(qsTr("%n track(s)", "", player.queueModel.count), player.queueModel.count)
                  + (leftSeconds >= 60 ? " · " + qsTr("%1 left").arg(Theme.fmtMinutes(leftSeconds)) : "")
            color: Theme.textDim; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(12); anchors.verticalCenter: parent.verticalCenter; textFormat: Text.PlainText
        }
    }

    function removeRow(i, keepFocus) {
        player.removeAt(i)
        Nav.notifyAction(qsTr("Removed from the queue"), qsTr("Undo"), function () { player.undoQueue() })
        if (keepFocus) Qt.callLater(function () {  // the keyboard stays on the row that took its place
            var row = list.itemAtIndex(Math.min(i, list.count - 1))
            if (row) row.forceActiveFocus()
        })
    }
    // the buttons share the title's line when they fit, else they go below it, wrapping onto as many lines as
    // the panel's width needs (in one row, Export and Save were pushed out of sight off the left)
    readonly property bool stacked: head.width + actions.naturalWidth + 18 + 14 + 16 > panel.width
    Flow {
        id: actions
        objectName: "queueActions"
        readonly property real naturalWidth: {
            var w = 0, n = 0
            for (var i = 0; i < children.length; i++)
                if (children[i].visible) { w += children[i].implicitWidth; n++ }
            return w + Math.max(0, n - 1) * spacing
        }
        x: panel.stacked ? 14 : panel.width - 14 - width
        width: panel.stacked ? panel.width - 28 : naturalWidth
        y: panel.stacked ? head.y + head.height + 10 : head.y + (head.height - height) / 2
        spacing: 8
        PillButton {
            height: 30
            text: qsTr("Export")
            enabled: player.queueModel.count > 0
            onClicked: Nav.exportPlaylist("queue", qsTr("Queue"))
        }
        PillButton {
            objectName: "saveQueue"
            height: 30
            text: qsTr("Save")
            enabled: player.queueModel.count > 0
            onClicked: saveDlg.open()
        }
        PillButton {
            objectName: "undoQueue"
            height: 30
            visible: player.canUndoQueue
            text: qsTr("Undo")
            Accessible.description: player.undoLabel
            ToolTip.visible: undoHover.hovered
            ToolTip.text: qsTr("Undo: %1 (Ctrl+Z)").arg(player.undoLabel)
            ToolTip.delay: 400
            HoverHandler { id: undoHover }
            onClicked: player.undoQueue()
        }
        PillButton {
            objectName: "shuffleUpcoming"
            height: 30
            visible: player.upcomingCount > 1 && !player.shuffle
            text: qsTr("Shuffle")
            Accessible.description: qsTr("Mix up the order of the songs still to come")
            onClicked: { player.shuffleUpcoming(); Nav.notifyAction(qsTr("Upcoming songs shuffled"), qsTr("Undo"), function () { player.undoQueue() }) }
        }
        PillButton {
            objectName: "flowUpcoming"
            height: 30
            visible: player.upcomingCount > 1 && !player.shuffle && shell.features.soundsLike !== false
                     && typeof soundsLike !== "undefined"
            text: qsTr("Smooth order")
            Accessible.description: qsTr("Order the songs still to come so each leads into the one most like it in sound")
            onClicked: soundsLike.flowQueue()
        }
        PillButton {
            objectName: "clearUpcoming"
            height: 30
            visible: player.upcomingCount > 0
            text: qsTr("Clear upcoming")
            Accessible.description: qsTr("Remove the songs still to come, keeping the one playing")
            onClicked: { player.clearUpcoming(); Nav.notifyAction(qsTr("Upcoming songs cleared"), qsTr("Undo"), function () { player.undoQueue() }) }
        }
        PillButton {
            height: 30
            text: qsTr("Clear")
            enabled: list.count > 0
            onClicked: { player.clearQueue(); Nav.notifyAction(qsTr("Queue cleared"), qsTr("Undo"), function () { player.undoQueue() }) }
        }
    }
    Dialog {
        id: saveDlg
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        title: qsTr("Save queue as playlist")
        standardButtons: Dialog.Ok | Dialog.Cancel
        onOpened: { saveField.text = ""; saveField.forceActiveFocus() }
        onAccepted: {
            var name = saveField.text.trim()
            if (!name.length) return
            var id = userLib.saveQueueAsPlaylist(name)
            if (id >= 0) Nav.openPlaylist(id)
        }
        TextField {
            id: saveField; implicitWidth: 280; placeholderText: qsTr("Playlist name"); selectByMouse: true
            onAccepted: if (text.trim().length) saveDlg.accept()  // no nameless playlists
            onTextChanged: { var b = saveDlg.standardButton(Dialog.Ok); if (b) b.enabled = text.trim().length > 0 }
            onVisibleChanged: if (visible) { var b = saveDlg.standardButton(Dialog.Ok); if (b) b.enabled = text.trim().length > 0 }
        }
    }
    // A selection carried here (see PickDrag) goes on the end of the queue
    DropArea {
        id: selectionDrop
        anchors.fill: parent
        keys: ["hallucinate/selection"]
        onDropped: function (drop) {
            var p = Selection.songPaths()
            userLib.enqueuePaths(p)
            Selection.clear()
            Nav.notify(Theme.counted(qsTr("%n song(s) added to the queue", "", p.length), p.length))
            drop.accept()
        }
        Rectangle {
            anchors.fill: parent
            visible: selectionDrop.containsDrag
            color: "transparent"
            border.color: Theme.accent
            border.width: 2
            Text {
                textFormat: Text.PlainText
                anchors.centerIn: parent
                text: qsTr("Drop to add to queue")
                color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(16); font.weight: Font.DemiBold
            }
        }
    }
    DropArea {
        id: queueDrop
        anchors.fill: parent
        keys: ["text/uri-list"]
        onDropped: function (drop) {
            if (!drop.hasUrls) return
            library.playDropped(drop.urls, true)
            drop.acceptProposedAction()
        }
        Rectangle {
            anchors.fill: parent
            visible: queueDrop.containsDrag
            color: "transparent"
            border.color: Theme.accent
            border.width: 2
            Text {
                textFormat: Text.PlainText
                anchors.centerIn: parent
                text: qsTr("Drop to add to queue")
                color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(16); font.weight: Font.DemiBold
            }
        }
    }
    EmptyState {
        visible: player.queueModel.count === 0
        anchors.centerIn: parent
        icon: "queue"
        title: qsTr("The queue is empty")
        hint: qsTr("Play an album or a song, or turn on radio to keep the music going.")
    }
    ListView {
        WheelScroll {}  // the mouse wheel: even notches, hi-res wheels too
        id: list
        anchors { top: panel.stacked ? actions.bottom : head.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom }
        anchors.leftMargin: 8; anchors.rightMargin: 4
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: player.queueModel
        currentIndex: player.currentIndex
        ScrollBar.vertical: ScrollBar {}
        onCurrentIndexChanged: if (dragFrom < 0) positionViewAtIndex(currentIndex, ListView.Contain)
        onVisibleChanged: if (visible && currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Center)  // opens on what's playing
        property int dragFrom: -1
        property int dragTo: -1
        property real dragY: 0
        // Auto-scroll while dragging near the top/bottom edge
        Timer {
            interval: 30; repeat: true; running: list.dragFrom >= 0
            onTriggered: {
                var step = list.dragY < 40 ? -12 : (list.dragY > list.height - 40 ? 12 : 0)
                if (step) list.contentY = Math.max(0, Math.min(list.contentHeight - list.height, list.contentY + step))
                if (list.dragFrom >= 0) list.dragTo = Math.max(0, Math.min(list.count - 1, list.indexAt(list.width / 2, list.dragY + list.contentY)))
            }
        }
        Rectangle {
            z: 5; visible: list.dragFrom >= 0 && list.dragTo >= 0 && list.dragTo !== list.dragFrom
            width: list.width - 20; height: 2; color: Theme.accent
            x: 4
            y: list.dragTo * 54 - list.contentY + (list.dragTo > list.dragFrom ? 54 : 0) - 1
        }
        delegate: Rectangle {
            id: qrow
            width: ListView.view.width - 10
            height: 54
            radius: Theme.radiusSmall
            Pick { id: qpick; target: qrow; kind: "queue"; entry: ({ index: index, title: model.title, path: model.path }); source: player.queueModel; index: index }
            color: qpick.selected ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, hh.hovered ? 0.24 : 0.17)
                                  : hh.hovered ? Theme.surface : "transparent"
            HoverHandler { id: hh }
            opacity: ListView.view.dragFrom === index ? 0.4 : 1
            activeFocusOnTab: true
            Keys.onReturnPressed: player.playIndex(index)
            Keys.onPressed: function (e) {
                if (qpick.keys(e)) return
                // Delete on a selected entry takes the whole selection out
                if (e.key === Qt.Key_Delete && !e.modifiers && qpick.selected && Selection.count > 1) {
                    var n = Selection.count
                    player.removeIndexes(Selection.items.map(function (i) { return parseInt(i.key) }))
                    Selection.clear()
                    Nav.notifyAction(Theme.counted(qsTr("%n song(s) removed from the queue", "", n), n), qsTr("Undo"), function () { player.undoQueue() })
                    e.accepted = true
                    return
                }
                if ((e.modifiers & Qt.AltModifier) && e.key === Qt.Key_Up && index > 0) { player.moveItem(index, index - 1); e.accepted = true }
                else if ((e.modifiers & Qt.AltModifier) && e.key === Qt.Key_Down && index < ListView.view.count - 1) { player.moveItem(index, index + 1); e.accepted = true }
                else if (e.key === Qt.Key_Delete && !e.modifiers) { panel.removeRow(index, true); e.accepted = true }
            }
            Accessible.role: Accessible.ListItem
            Accessible.name: model.title + ", " + model.artist
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onPressAndHold: if (!PickDrag.pick) Nav.trackMenu(model.path, model.title, "queue", index)
                onPressed: function (mouse) { qpick.press(this, mouse) }
                onPositionChanged: function (mouse) { qpick.move(this, mouse) }
                onReleased: qpick.release(this)
                onCanceled: qpick.cancel(this)
                onClicked: function (mouse) {
                    if (mouse.button === Qt.RightButton) Nav.trackMenu(model.path, model.title, "queue", index)
                    else if (!qpick.click(mouse)) player.playIndex(index)
                }
            }
            MouseArea {
                id: grip
                width: 22; height: parent.height
                anchors.right: rm.left
                cursorShape: Qt.SizeVerCursor
                preventStealing: true
                function upd(mouse) {
                    var p = mapToItem(list, mouse.x, mouse.y)
                    list.dragY = p.y
                    list.dragTo = Math.max(0, Math.min(list.count - 1, list.indexAt(list.width / 2, p.y + list.contentY)))
                }
                onPressed: function (mouse) { list.dragFrom = index; upd(mouse) }
                onPositionChanged: function (mouse) { if (pressed) upd(mouse) }
                onReleased: {
                    var from = list.dragFrom, to = list.dragTo
                    list.dragFrom = -1; list.dragTo = -1
                    if (from >= 0 && to >= 0 && from !== to) player.moveItem(from, to)
                }
                onCanceled: { list.dragFrom = -1; list.dragTo = -1 }
                // a reorder handle (#126: two "⋮" read as menus that did nothing), shown on the row you point at
                hoverEnabled: true
                Icon {
                    anchors.centerIn: parent
                    width: 14; height: 14
                    name: "grip"
                    color: grip.containsMouse || grip.pressed ? Theme.text : Theme.textDim
                    opacity: hh.hovered || grip.pressed ? 1 : 0
                }
                ToolTip.visible: containsMouse && !pressed
                ToolTip.text: qsTr("Drag to reorder")
                ToolTip.delay: 500
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Drag to reorder (or Alt+↑ / Alt+↓)")
            }
            Cover { id: art; x: 6; anchors.verticalCenter: parent.verticalCenter; width: 38; height: 38; radius: Theme.radiusSmall; source: model.artUrl }
            Column {
                anchors { left: art.right; leftMargin: 10; right: grip.left; rightMargin: 2; verticalCenter: parent.verticalCenter }
                spacing: 2
                Text {
                    textFormat: Text.PlainText
                    width: parent.width; text: model.title; elide: Text.ElideRight; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13)
                    color: index === player.currentIndex ? Theme.accent : Theme.text
                }
                Text { width: parent.width; text: model.artist; elide: Text.ElideRight; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(11); color: Theme.textDim; textFormat: Text.PlainText }
            }
            IconButton {
                id: rm
                anchors { right: parent.right; rightMargin: 2; verticalCenter: parent.verticalCenter }
                icon: "close"; size: 12
                opacity: hh.hovered ? 1 : 0
                onClicked: panel.removeRow(index)
            }
        }
    }
}
