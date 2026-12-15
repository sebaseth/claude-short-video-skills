// Face center per image with Apple Vision, for zooms that follow the face.
// Usage: swift face_track.swift frame1.png frame2.png ...   -> "<path> <center_x> <center_y> <face_width>" or "NONE"
// Extract frames every 0.5 s first: ffmpeg -i cut.mp4 -vf fps=2 f_%04d.png
import Vision
import AppKit
for p in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: p), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("\(p) ERR"); continue }
    let req = VNDetectFaceRectanglesRequest()
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    let w = Double(cg.width), h = Double(cg.height)
    if let f = (req.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) {
        let b = f.boundingBox
        print("\(p) \(Int(b.midX*w)) \(Int((1-b.midY)*h)) \(Int(b.width*w))")
    } else { print("\(p) NONE") }
}
