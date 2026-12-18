import SwiftUI
import Security

struct Ticket: Decodable, Identifiable {
    let id, team, goal, status: String
    let destination: String?
}
struct Member: Decodable { let role, title, state: String }
struct Board: Decodable {
    var families: [[Member]]? = nil
    let tasks: [Ticket]
    let teams: [String]
}
struct History: Decodable {
    struct Entry: Decodable { let role, text: String }
    let history: [Entry]
}

enum Vault {
    static let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "dev.velvet.relay",
        kSecAttrAccount as String: "nodes"
    ]
    static func load() -> [String: String] {
        var q = query
        q[kSecReturnData as String] = true
        var item: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &item) == errSecSuccess,
              let data = item as? Data else { return [:] }
        return (try? JSONDecoder().decode([String: String].self, from: data)) ?? [:]
    }
    static func save(_ nodes: [String: String]) throws {
        var fields: [String: Any] = [kSecValueData as String: try JSONEncoder().encode(nodes)]
        var status = SecItemUpdate(query as CFDictionary, fields as CFDictionary)
        if status == errSecItemNotFound {
            fields[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
            status = SecItemAdd(query.merging(fields) { _, new in new } as CFDictionary, nil)
        }
        if status != errSecSuccess { throw URLError(.cannotWriteToFile) }
    }
}

struct RelayView: View {
    @State private var nodes = Vault.load()
    @State private var origin = ""
    @State private var link = ""
    @State private var team = "software"
    @State private var goal = ""
    @State private var error = ""
    @State private var board = Board(tasks: [], teams: [])
    @State private var reports = ""
    @State private var selected: Ticket?
    @State private var decision = ""
    @State private var followup = ""
    @State private var note = ""

    func request(_ fields: [String: String], at server: String) async throws -> Data {
        guard let url = URL(string: server + "/board"), let key = nodes[server] else {
            throw URLError(.userAuthenticationRequired)
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("Bearer " + key, forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try JSONEncoder().encode(fields)
        let (data, response) = try await URLSession.shared.data(for: req)
        guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
        return data
    }

    func send(_ action: String = "list", _ id: String = "") {
        let server = origin
        let payload = ["action":action,"id":id,"team":team,"goal":goal,"note":note]
        Task {
            do {
                error = ""
                if action != "list" {
                    let response = try await request(payload, at: server)
                    if origin != server { return }
                    if action == "show" {
                        let log = try JSONDecoder().decode(History.self, from: response)
                        reports = log.history.map { $0.role + "\n" + $0.text }.joined(separator:"\n\n")
                    }
                    if ["new", "follow"].contains(action) { goal = ""; followup = "" }
                    note = ""
                }
                let data = try await request(["action":"list"], at: server)
                if origin != server { return }
                board = try JSONDecoder().decode(Board.self, from: data)
                if !board.teams.contains(team) { team = board.teams.first ?? "software" }
            } catch { self.error = error.localizedDescription }
        }
    }

    func choose(_ name: String) {
        origin = name
        selected = nil
        followup = ""
        goal = ""
        note = ""
        reports = ""
        board = Board(tasks: [], teams: [])
        if !name.isEmpty { send() }
    }

    func pair() {
        guard var url = URLComponents(string: link.trimmingCharacters(in: .whitespacesAndNewlines)),
              let host = url.host, url.user == nil, url.password == nil,
              url.scheme == "https" || (url.scheme == "http" && host == "127.0.0.1"),
              let key = url.fragment, key.count >= 24 else {
            error = "Paste the complete private HTTPS link."
            return
        }
        url.fragment = nil
        url.path = ""
        url.query = nil
        guard let server = url.string else { return }
        var next = nodes
        next[server] = key
        do {
            try Vault.save(next)
            nodes = next
            link = ""
            choose(server)
        } catch { self.error = error.localizedDescription }
    }

    @ViewBuilder func card(_ ticket: Ticket) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(ticket.team + " · " + ticket.status).font(.caption)
            if let peer = ticket.destination { Text("Send to " + peer).bold() }
            Text(ticket.goal)
            HStack {
                Button("Reports") { send("show", ticket.id) }
                if ticket.status == "done" {
                    Button("Follow up") { followup = ticket.id }
                }
                if ["pending","paused","running","ready"].contains(ticket.status) {
                    let action = ["pending","paused"].contains(ticket.status) ? "approve" : "pause"
                    Button(action.capitalized) { decision = action; selected = ticket }
                    Button("Cancel", role: .destructive) { decision = "cancel"; selected = ticket }
                }
            }.buttonStyle(.borderless)
        }
    }

    var body: some View {
        NavigationStack {
            List {
                Section("Computers") {
                    SecureField("Private pairing link", text: $link).textInputAutocapitalization(.never)
                    Button("Pair node") { pair() }
                    ForEach(nodes.keys.sorted(), id: \.self) { name in
                        Button((name == origin ? "✓ " : "") + name) { choose(name) }
                            .swipeActions {
                                Button("Forget", role: .destructive) {
                                    var next = nodes
                                    next[name] = nil
                                    do {
                                        try Vault.save(next)
                                        nodes = next
                                        if origin == name { choose("") }
                                    } catch { self.error = error.localizedDescription }
                                }
                            }
                    }
                }
                if !error.isEmpty { Text(error).foregroundStyle(.red) }
                if !origin.isEmpty {
                    ForEach(Array((board.families ?? []).enumerated()), id: \.offset) { _, family in
                        Section("Your agent team") {
                            ForEach(Array(family.enumerated()), id: \.offset) { _, member in
                                VStack(alignment: .leading) {
                                    Text(member.role + " · " + member.state).font(.caption)
                                    Text(member.title)
                                }
                            }
                        }
                    }
                    Section(followup.isEmpty ? "New task" : "Follow up") {
                        if followup.isEmpty {
                            Picker("Team", selection: $team) {
                                ForEach(board.teams, id: \.self) { Text($0).tag($0) }
                            }
                        } else { Button("Clear follow-up") { followup = "" } }
                        TextField("Goal", text: $goal, axis: .vertical)
                        Button("Submit") { send(followup.isEmpty ? "new" : "follow", followup) }.disabled(goal.isEmpty)
                    }
                    if !reports.isEmpty { Section("Reports") { Text(reports).textSelection(.enabled) } }
                    Section("Tasks") { ForEach(board.tasks.reversed()) { item in card(item) } }
                }
            }
            .navigationTitle("Velvet Relay")
            .toolbar { Button("Refresh") { send() }.disabled(origin.isEmpty) }
            .alert(decision.capitalized + " task?", isPresented: Binding(get: { selected != nil },
                set: { if !$0 { selected = nil } }), presenting: selected) { item in
                TextField("Optional note", text: $note)
                Button("Confirm") { send(decision, item.id) }
                Button("Back", role: .cancel) { note = "" }
            } message: { item in Text(item.goal) }
        }
    }
}

@main struct VelvetRelay: App {
    var body: some Scene { WindowGroup { RelayView() } }
}
