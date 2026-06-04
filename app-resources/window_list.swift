import CoreGraphics
import Foundation

let options: CGWindowListOption = [.optionOnScreenOnly, .excludeDesktopElements]
guard let windows = CGWindowListCopyWindowInfo(options, kCGNullWindowID) as? [[String: Any]] else {
    exit(1)
}

var result: [[String: Any]] = []

for window in windows {
    guard
        let id = window[kCGWindowNumber as String] as? Int,
        let owner = window[kCGWindowOwnerName as String] as? String
    else {
        continue
    }

    let name = window[kCGWindowName as String] as? String ?? ""
    let bounds = window[kCGWindowBounds as String] as? [String: Any] ?? [:]
    result.append([
        "id": id,
        "owner": owner,
        "name": name,
        "bounds": bounds
    ])
}

let data = try JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted])
FileHandle.standardOutput.write(data)
