import QtQuick
import QtQuick.Controls
import "."

// Tags from file names: read titles, artists, albums and numbers out of the songs' file and folder names with a
// pattern ("{track} - {artist} - {title}"). A preview shows what each song would get; nothing is written before
// "Save", and the last one can be undone. Opened from the tag editor, for the songs it's editing.
Dialog {
    id: dlg
    objectName: "nameTagsDialog"
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(820, (parent ? parent.width : 820) - 40)
    height: Math.min(680, (parent ? parent.height : 680) - 60)
    modal: true
    title: Theme.counted(qsTr("Tags from the file names of %n song(s)", "", paths.length), paths.length)
    property var paths: []
    readonly property var plan: metaEditor.nameTagsPlan
    property string pattern: shell.uiValue("nameTagsPattern", metaEditor.nameTagPresets[0])
    readonly property var labels: ({ title: qsTr("Title"), artist: qsTr("Artist"), album: qsTr("Album"), album_artist: qsTr("Album artist"),
                                     track_no: qsTr("Track #"), disc_no: qsTr("Disc #"), year: qsTr("Year") })
    function show(list) { paths = list || []; open() }
    function preview() { metaEditor.previewNameTags(pattern.trim(), paths) }
    function changeText(changes) {
        var out = []
        for (var k in changes) {
            var now = changes[k][0], next = changes[k][1]
            out.push((labels[k] || k) + ": " + (now === "" || now === 0 ? "—" : now) + " → " + next)
        }
        return out.join("   ")
    }
    onOpened: preview()
    onPatternChanged: if (opened) previewTimer.restart()
    Timer { id: previewTimer; interval: 400; onTriggered: dlg.preview() }

    footer: Row {
        spacing: 10
        padding: 16
        layoutDirection: Qt.RightToLeft
        PillButton {
            objectName: "nameTagsSave"
            primary: true
            text: Theme.counted(qsTr("Save %n song(s)", "", dlg.plan.count || 0), dlg.plan.count || 0)
            enabled: (dlg.plan.count || 0) > 0 && !metaEditor.nameTagsPreviewing && !previewTimer.running && !metaEditor.busy
            onClicked: {
                shell.setUiValue("nameTagsPattern", dlg.pattern.trim())
                metaEditor.saveNameTags()
                dlg.close()
            }
        }
        PillButton { text: qsTr("Close"); onClicked: dlg.close() }
        PillButton {
            objectName: "nameTagsUndo"
            visible: metaEditor.nameTagsCanUndo
            enabled: !metaEditor.busy
            text: qsTr("Undo the last one")
            onClicked: { metaEditor.undoNameTags(); dlg.close() }
        }
    }

    Column {
        id: head
        width: dlg.availableWidth
        spacing: 10
        Text {
            textFormat: Text.PlainText
            width: parent.width
            wrapMode: Text.WordWrap
            text: qsTr("For songs with good file names and poor tags. Each “/” in the pattern steps up one folder; underscores count as spaces. Nothing is written until you save, and the last save can be undone.")
            color: Theme.textDim; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(12)
        }
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: metaEditor.nameTagPresets
                Chip {
                    required property string modelData
                    text: modelData
                    selected: dlg.pattern === modelData
                    onClicked: dlg.pattern = modelData
                }
            }
        }
        TextField {
            id: patternField
            objectName: "nameTagsPattern"
            width: parent.width
            selectByMouse: true
            text: dlg.pattern
            onTextEdited: dlg.pattern = text
            color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13)
            background: Rectangle { radius: Theme.radiusSmall; color: Theme.surface; border.color: patternField.activeFocus ? Theme.accent : Theme.border; Bevel { sunken: true } }
            Accessible.name: qsTr("File name pattern")
        }
        Text {
            textFormat: Text.PlainText
            width: parent.width
            wrapMode: Text.WordWrap
            text: qsTr("Parts: {title} {artist} {album} {albumartist} {track} {disc} {year}, and {ignore} for a part to skip.")
            color: Theme.textDim; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(11)
        }
        Text {
            objectName: "nameTagsSummary"
            textFormat: Text.PlainText
            width: parent.width
            wrapMode: Text.WordWrap
            text: metaEditor.nameTagsPreviewing ? qsTr("Reading the names…")
                  : dlg.plan.error ? dlg.plan.error
                  : [Theme.counted(qsTr("%n song(s) to change", "", dlg.plan.count || 0), dlg.plan.count || 0),
                     dlg.plan.same ? Theme.counted(qsTr("%n already match", "", dlg.plan.same), dlg.plan.same) : "",
                     dlg.plan.unmatched ? Theme.counted(qsTr("%n don't fit the pattern", "", dlg.plan.unmatched), dlg.plan.unmatched) : "",
                     dlg.plan.skipped ? Theme.counted(qsTr("%n left as they are (CUE sheets, music servers)", "", dlg.plan.skipped), dlg.plan.skipped) : ""]
                    .filter(function (x) { return x }).join("  ·  ")
            color: dlg.plan.error ? Theme.error : Theme.text
            font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13); font.weight: Font.DemiBold
        }
    }
    ListView {
        WheelScroll {}
        id: list
        objectName: "nameTagsList"
        anchors { left: parent.left; right: parent.right; top: head.bottom; topMargin: 10; bottom: parent.bottom }
        clip: true
        model: dlg.plan.songs || []
        spacing: 2
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        delegate: Column {
            required property var modelData
            width: list.width - 12
            spacing: 1
            Text {
                textFormat: Text.PlainText; width: parent.width; elide: Text.ElideMiddle
                text: modelData.name
                color: Theme.textDim; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(11)
            }
            Text {
                textFormat: Text.PlainText; width: parent.width; wrapMode: Text.WordWrap
                text: dlg.changeText(modelData.changes)
                color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(12)
            }
        }
        footer: Text {
            textFormat: Text.PlainText
            visible: (dlg.plan.count || 0) > (dlg.plan.songs || []).length
            topPadding: 6
            text: qsTr("…and %1 more").arg(Theme.num((dlg.plan.count || 0) - (dlg.plan.songs || []).length))
            color: Theme.textDim; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(11)
        }
    }
}
