// Logs the Mac cursor for the edit's cursor smoothing / click rings. No permissions needed (polls, no event tap).
// usage: cursorlog <out.json>      stops on SIGINT / SIGTERM and writes
//   { "clock": "uptime", "t0": <systemUptime at start>, "scale": 2, "size": [w,h] (main display px),
//     "points": [[t, x, y], ...], "clicks": [t, ...] }       t = seconds since t0, x/y = main-display pixels, top-left origin
// systemUptime is the same mach host clock ffmpeg's avfoundation stamps frames with, so rec.sh can line the two up.
import AppKit
import Foundation

let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "cursor.json"
let screen = NSScreen.main!
let scale = screen.backingScaleFactor
let hPt = screen.frame.height
let t0 = ProcessInfo.processInfo.systemUptime
var points: [[Double]] = []
var clicks: [Double] = []
var wasDown = false
var last = NSPoint(x: -1, y: -1)

func write() {
  let json: [String: Any] = [
    "clock": "uptime", "t0": t0, "scale": scale,
    "size": [screen.frame.width * scale, hPt * scale], "points": points, "clicks": clicks,
  ]
  let data = try! JSONSerialization.data(withJSONObject: json)
  try! data.write(to: URL(fileURLWithPath: out))
  FileHandle.standardError.write("cursorlog: \(points.count) points, \(clicks.count) clicks -> \(out)\n".data(using: .utf8)!)
  exit(0)
}
var sources: [DispatchSourceSignal] = []
for sig in [SIGINT, SIGTERM] {
  signal(sig, SIG_IGN)
  let src = DispatchSource.makeSignalSource(signal: sig, queue: .main)
  src.setEventHandler { write() }
  src.resume()
  sources.append(src)
}
let timer = DispatchSource.makeTimerSource(queue: .main)
timer.schedule(deadline: .now(), repeating: .milliseconds(8))
timer.setEventHandler {
  let t = ProcessInfo.processInfo.systemUptime - t0
  let p = NSEvent.mouseLocation
  let down = NSEvent.pressedMouseButtons & 1 == 1
  if down && !wasDown { clicks.append((t * 1000).rounded() / 1000) }
  wasDown = down
  if p != last {
    last = p
    points.append([(t * 1000).rounded() / 1000, (p.x * scale * 10).rounded() / 10, ((hPt - p.y) * scale * 10).rounded() / 10])
  }
}
timer.resume()
FileHandle.standardError.write("cursorlog: logging to \(out) (Ctrl-C to stop)\n".data(using: .utf8)!)
dispatchMain()
