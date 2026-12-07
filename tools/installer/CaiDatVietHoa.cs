// Trình cài đặt bản Việt hóa PvZ Fusion 4.2. Một file EXE duy nhất, không chứa dữ liệu game:
// chỉ chứa các file delta (phần thay đổi) và áp chúng lên game người chơi đang có (bản tiếng Trung 4.2
// gốc hoặc bản tiếng Anh Hotfix 4).
// Biên dịch: xem tools/package.py (csc .NET Framework 4, kèm /resource cho delta và manifest).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;

static class Program
{
    public const string Version = "1.0.0";
    const string Exe = "PlantsVsZombiesRH.exe";
    const string BackupDir = "VietHoa_SaoLuu";
    const string Bundle = "PlantsVsZombiesRH_Data/data.unity3d";
    const string Metadata = "PlantsVsZombiesRH_Data/il2cpp_data/Metadata/global-metadata.dat";
    static readonly string[] Files = { Bundle, Metadata };
    const string CheckFile = "GameAssembly.dll";

    class Entry { public string Path, Chinese, English, Vietnamese; }

    [STAThread]
    static int Main(string[] args)
    {
        Console.OutputEncoding = Encoding.UTF8;
        Console.InputEncoding = Encoding.UTF8;
        bool quiet = args.Contains("--yes");
        try
        {
            var manifest = LoadManifest();
            string action = args.FirstOrDefault(a => a == "--install" || a == "--uninstall" || a == "--check");
            string game = args.SkipWhile(a => a != "--game").Skip(1).FirstOrDefault();
            Console.WriteLine("=== Việt hóa Plants vs. Zombies Fusion 4.2 — phiên bản " + Version + " ===");
            Console.WriteLine("Dựa trên bản dịch tiếng Anh Hotfix 4 (Tproplay). Không đổi save, không cần mạng.\n");
            game = game ?? ChooseGame(quiet);
            game = (game ?? "").Trim().Trim('"');
            if (!IsGame(game)) throw new Exception("Không tìm thấy " + Exe + " trong: " + game);
            Console.WriteLine("Thư mục game: " + game);
            if (action == null)
            {
                Console.WriteLine("\n  1. Cài tiếng Việt\n  2. Gỡ tiếng Việt (khôi phục bản trước khi cài)\n  3. Kiểm tra trạng thái\n");
                string c = Ask("Chọn 1/2/3: ");
                action = c == "1" ? "--install" : c == "2" ? "--uninstall" : "--check";
            }
            if (action != "--check" && Process.GetProcessesByName("PlantsVsZombiesRH").Length > 0)
                throw new Exception("Game đang chạy. Hãy đóng game rồi chạy lại.");
            if (action == "--install") Install(game, manifest);
            else if (action == "--uninstall") Uninstall(game, manifest);
            else Check(game, manifest);
            if (!quiet) Ask("\nNhấn Enter để đóng...");
            return 0;
        }
        catch (Exception e)
        {
            Console.ForegroundColor = ConsoleColor.Red;
            Console.WriteLine("\nLỖI: " + e.Message);
            Console.ResetColor();
            if (!quiet) Ask("\nNhấn Enter để đóng...");
            return 1;
        }
    }

    static string Ask(string prompt) { Console.Write(prompt); return Console.ReadLine(); }

    // ---------- tìm thư mục game ----------

    static bool IsGame(string dir)
    {
        return !string.IsNullOrEmpty(dir) && File.Exists(Path.Combine(dir, Exe))
            && File.Exists(Path.Combine(dir, Bundle));
    }

    static string ChooseGame(bool quiet)
    {
        var d = new DirectoryInfo(AppDomain.CurrentDomain.BaseDirectory);
        for (int i = 0; i < 3 && d != null; i++, d = d.Parent)
            if (IsGame(d.FullName)) return d.FullName;
        Console.WriteLine("Đang tìm thư mục game trên máy...");
        var found = Search();
        if (found.Count == 1 && quiet) return found[0];
        if (found.Count > 0)
        {
            for (int i = 0; i < found.Count; i++) Console.WriteLine("  " + (i + 1) + ". " + found[i]);
            string pick = Ask(found.Count == 1
                ? "Nhấn Enter để dùng thư mục trên, hoặc dán đường dẫn khác: "
                : "Chọn số thứ tự (1-" + found.Count + "), hoặc dán đường dẫn khác: ");
            int n;
            if (string.IsNullOrWhiteSpace(pick) && found.Count == 1) return found[0];
            if (int.TryParse(pick, out n) && n >= 1 && n <= found.Count) return found[n - 1];
            if (!string.IsNullOrWhiteSpace(pick)) return pick;
        }
        if (quiet) return null;
        Console.WriteLine("Chưa tìm thấy game. Hãy chọn thư mục chứa " + Exe + " trong cửa sổ vừa mở.");
        using (var dlg = new System.Windows.Forms.FolderBrowserDialog())
        {
            dlg.Description = "Chọn thư mục game PvZ Fusion 4.2 (thư mục chứa " + Exe + ")";
            if (dlg.ShowDialog() == System.Windows.Forms.DialogResult.OK) return dlg.SelectedPath;
        }
        return Ask("Kéo thả hoặc dán đường dẫn thư mục game (chứa " + Exe + "): ");
    }

    static List<string> Search()
    {
        var roots = new List<string>();
        string home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        foreach (var sub in new[] { "Desktop", "Downloads", "Documents", "OneDrive\\Desktop", "Games" })
            roots.Add(Path.Combine(home, sub));
        foreach (var drive in DriveInfo.GetDrives())
            if (drive.DriveType == DriveType.Fixed && drive.IsReady) roots.Add(drive.RootDirectory.FullName);
        var result = new List<string>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var r in roots) Walk(r, 0, result, seen);
        return result;
    }

    static readonly string[] Skip = { "Windows", "$Recycle.Bin", "ProgramData", "AppData", "System Volume Information",
                                      "node_modules", ".git", "VietHoa_SaoLuu" };

    static void Walk(string dir, int depth, List<string> result, HashSet<string> seen)
    {
        if (depth > 3 || !seen.Add(dir)) return;
        if (IsGame(dir)) { result.Add(dir); return; }
        string[] subs;
        try { subs = Directory.GetDirectories(dir); } catch { return; }
        foreach (var s in subs)
            if (!Skip.Contains(Path.GetFileName(s), StringComparer.OrdinalIgnoreCase)) Walk(s, depth + 1, result, seen);
    }

    // ---------- manifest, hash, trạng thái ----------

    static Stream Resource(string name)
    {
        var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
        if (s == null) throw new Exception("Bộ cài bị hỏng (thiếu " + name + "). Hãy tải lại.");
        return s;
    }

    static List<Entry> LoadManifest()
    {
        // Minimal parser for the fixed manifest format written by build.py.
        string text;
        using (var r = new StreamReader(Resource("vietnamese-manifest.json"), Encoding.UTF8)) text = r.ReadToEnd();
        var list = new List<Entry>();
        foreach (var block in text.Split('{').Skip(2))
        {
            Func<string, string> get = key =>
            {
                int i = block.IndexOf("\"" + key + "\"");
                if (i < 0) return null;
                int a = block.IndexOf('"', block.IndexOf(':', i) + 1) + 1;
                return block.Substring(a, block.IndexOf('"', a) - a);
            };
            if (get("path") != null)
                list.Add(new Entry { Path = get("path"), Chinese = get("chinese"), English = get("english"), Vietnamese = get("vietnamese") });
        }
        if (list.Count == 0) throw new Exception("Manifest trong bộ cài không hợp lệ.");
        return list;
    }

    static string Hex(byte[] b) { return BitConverter.ToString(b).Replace("-", "").ToLowerInvariant(); }

    static string Sha(string path)
    {
        using (var s = File.OpenRead(path))
        using (var h = SHA256.Create())
            return Hex(h.ComputeHash(s));
    }

    static Entry Find(List<Entry> m, string rel) { return m.First(e => e.Path == rel); }

    static string FileState(string game, Entry e)
    {
        string path = Path.Combine(game, e.Path);
        if (!File.Exists(path)) return "?";
        string h = Sha(path);
        if (h == e.Vietnamese) return "vi";
        if (h == e.English) return "en";
        if (h == e.Chinese) return "cn";
        // Bundle written by this installer: same content as the Vietnamese build, compressed differently.
        if (e.Path == Bundle)
        {
            try
            {
                var target = Delta.ReadTarget(Resource("en_bundle.vhd"));
                if (UnityFs.ContentSha(path) == target) return "vi";
            }
            catch (InvalidDataException) { }
        }
        return "?";
    }

    static string State(string game, List<Entry> m)
    {
        var check = Find(m, CheckFile);
        if (!File.Exists(Path.Combine(game, CheckFile))) return "unsupported";
        if (Sha(Path.Combine(game, CheckFile)) != check.English)
            return "unsupported";
        var states = Files.Select(rel => FileState(game, Find(m, rel))).Distinct().ToList();
        return states.Count == 1 ? states[0] : "mixed";
    }

    static void Check(string game, List<Entry> m)
    {
        Console.WriteLine("Đang kiểm tra SHA-256...");
        string s = State(game, m);
        var names = new Dictionary<string, string> {
            { "vi", "Đã cài tiếng Việt." }, { "en", "Bản tiếng Anh Hotfix 4 (có thể cài tiếng Việt)." },
            { "cn", "Bản tiếng Trung gốc 4.2 (có thể cài tiếng Việt)." },
            { "unsupported", "Không phải PvZ Fusion 4.2 được hỗ trợ (GameAssembly.dll khác)." },
            { "mixed", "Tệp game ở trạng thái lẫn lộn. Hãy gỡ rồi cài lại." }, { "?", "Tệp game đã bị sửa bởi bản mod khác." } };
        Console.WriteLine("Trạng thái: " + names[s]);
        Console.WriteLine(Directory.Exists(Path.Combine(game, BackupDir)) ? "Có bản sao lưu trong " + BackupDir : "Chưa có bản sao lưu.");
    }

    // ---------- cài / gỡ ----------

    static void Install(string game, List<Entry> m)
    {
        Console.WriteLine("Đang kiểm tra phiên bản game (SHA-256, mất khoảng 1 phút)...");
        string s = State(game, m);
        if (s == "vi") { Console.WriteLine("Game đã được Việt hóa, không cần cài lại."); return; }
        if (s == "unsupported") throw new Exception("GameAssembly.dll không khớp PvZ Fusion 4.2. Bản Việt hóa chỉ hỗ trợ 4.2.");
        if (s != "en" && s != "cn") throw new Exception("data.unity3d/global-metadata.dat không khớp bản 4.2 gốc hoặc tiếng Anh Hotfix 4 (có thể đã cài mod khác).");
        long need = 1200L << 20;
        var drive = new DriveInfo(Path.GetPathRoot(Path.GetFullPath(game)));
        if (drive.AvailableFreeSpace < need) throw new Exception("Ổ " + drive.Name + " cần trống ít nhất 1,2 GB để cài.");

        string backup = Path.Combine(game, BackupDir);
        foreach (var rel in Files)
        {
            string src = Path.Combine(game, rel), dst = Path.Combine(backup, rel);
            Directory.CreateDirectory(Path.GetDirectoryName(dst));
            if (!File.Exists(dst) || Sha(dst) != Sha(src))
            {
                Console.WriteLine("Sao lưu: " + rel);
                File.Copy(src, dst + ".tmp", true);
                if (Sha(dst + ".tmp") != Sha(src)) throw new Exception("Sao lưu không khớp: " + rel);
                if (File.Exists(dst)) File.Delete(dst);
                File.Move(dst + ".tmp", dst);
            }
        }
        string prefix = s == "en" ? "en_" : "cn_";
        try
        {
            foreach (var rel in Files)
            {
                string source = Path.Combine(backup, rel), target = Path.Combine(game, rel) + ".viethoa.tmp";
                Console.WriteLine("Áp bản Việt hóa: " + rel + " ...");
                if (rel == Bundle)
                {
                    string want = Delta.ApplyBundle(Resource(prefix + "bundle.vhd"), source, target);
                    Console.WriteLine("  Kiểm tra lại tệp vừa ghi...");
                    if (UnityFs.ContentSha(target) != want) throw new Exception("Kiểm tra sau khi ghi thất bại: " + rel);
                }
                else
                {
                    Delta.ApplyRaw(Resource(prefix + "metadata.vhd"), source, target);
                    if (Sha(target) != Find(m, rel).Vietnamese) throw new Exception("Kiểm tra sau khi ghi thất bại: " + rel);
                }
            }
        }
        catch
        {
            foreach (var rel in Files) File.Delete(Path.Combine(game, rel) + ".viethoa.tmp");
            throw;
        }
        foreach (var rel in Files)
        {
            string target = Path.Combine(game, rel);
            File.Delete(target);
            File.Move(target + ".viethoa.tmp", target);
        }
        if (State(game, m) != "vi") throw new Exception("Kiểm tra sau khi cài thất bại. Hãy chạy Gỡ để khôi phục.");
        Console.ForegroundColor = ConsoleColor.Green;
        Console.WriteLine("\nĐÃ CÀI XONG. Mở " + Exe + " để chơi bản tiếng Việt.");
        Console.ResetColor();
        Console.WriteLine("Bản gốc được giữ trong thư mục " + BackupDir + " (dùng để gỡ).");
    }

    static void Uninstall(string game, List<Entry> m)
    {
        string backup = Path.Combine(game, BackupDir);
        if (!Directory.Exists(backup)) throw new Exception("Không có thư mục sao lưu " + BackupDir + ".");
        foreach (var rel in Files)
        {
            var e = Find(m, rel);
            string b = Path.Combine(backup, rel);
            string h = File.Exists(b) ? Sha(b) : "";
            if (h != e.English && h != e.Chinese) throw new Exception("Bản sao lưu không hợp lệ: " + rel);
        }
        foreach (var rel in Files)
        {
            string target = Path.Combine(game, rel);
            Console.WriteLine("Khôi phục: " + rel);
            File.Copy(Path.Combine(backup, rel), target + ".restore.tmp", true);
            File.Delete(target);
            File.Move(target + ".restore.tmp", target);
        }
        string s = State(game, m);
        if (s != "en" && s != "cn") throw new Exception("Kiểm tra sau khi gỡ thất bại.");
        Directory.Delete(backup, true);
        Console.ForegroundColor = ConsoleColor.Green;
        Console.WriteLine("\nĐÃ GỠ XONG. Game trở về bản " + (s == "en" ? "tiếng Anh." : "tiếng Trung gốc."));
        Console.ResetColor();
    }
}

// ---------- LZ4 block format ----------
static class Lz4
{
    public static void Decode(byte[] src, int srcLen, byte[] dst, int dstLen)
    {
        int ip = 0, op = 0;
        while (true)
        {
            int token = src[ip++];
            int lit = token >> 4;
            if (lit == 15) { int b; do { b = src[ip++]; lit += b; } while (b == 255); }
            if (op + lit > dstLen || ip + lit > srcLen) throw new InvalidDataException("LZ4: dữ liệu hỏng");
            Buffer.BlockCopy(src, ip, dst, op, lit);
            ip += lit; op += lit;
            if (ip >= srcLen) break;
            int off = src[ip] | (src[ip + 1] << 8);
            ip += 2;
            int ml = token & 15;
            if (ml == 15) { int b; do { b = src[ip++]; ml += b; } while (b == 255); }
            ml += 4;
            int m = op - off;
            if (off == 0 || m < 0 || op + ml > dstLen) throw new InvalidDataException("LZ4: dữ liệu hỏng");
            for (int k = 0; k < ml; k++) dst[op++] = dst[m++];
        }
        if (op != dstLen) throw new InvalidDataException("LZ4: sai kích thước");
    }

    static readonly int[] Table = new int[1 << 16];

    static int Len(byte[] dst, int op, int n)
    {
        for (n -= 15; n >= 255; n -= 255) dst[op++] = 255;
        dst[op++] = (byte)n;
        return op;
    }

    /// Greedy LZ4 block compressor. dst must hold n + n/255 + 16 bytes. Returns compressed length.
    public static int Encode(byte[] src, int n, byte[] dst)
    {
        const int MinMatch = 4, MfLimit = 12, LastLiterals = 5;
        Array.Clear(Table, 0, Table.Length);
        int anchor = 0, ip = 0, op = 0;
        int limit = n - MfLimit, mEnd = n - LastLiterals;
        while (ip < limit)
        {
            uint seq = BitConverter.ToUInt32(src, ip);
            int h = (int)((seq * 2654435761u) >> 16);
            int cand = Table[h] - 1;
            Table[h] = ip + 1;
            if (cand < 0 || ip - cand > 65535 || BitConverter.ToUInt32(src, cand) != seq) { ip++; continue; }
            int ml = MinMatch;
            while (ip + ml < mEnd && src[ip + ml] == src[cand + ml]) ml++;
            while (ip > anchor && cand > 0 && src[ip - 1] == src[cand - 1]) { ip--; cand--; ml++; }
            int lit = ip - anchor, tok = op++;
            int t = (lit >= 15 ? 15 : lit) << 4;
            if (lit >= 15) op = Len(dst, op, lit);
            Buffer.BlockCopy(src, anchor, dst, op, lit);
            op += lit;
            int off = ip - cand;
            dst[op++] = (byte)off; dst[op++] = (byte)(off >> 8);
            int mc = ml - MinMatch;
            t |= mc >= 15 ? 15 : mc;
            if (mc >= 15) op = Len(dst, op, mc);
            dst[tok] = (byte)t;
            ip += ml;
            anchor = ip;
        }
        int last = n - anchor, tk = op++;
        dst[tk] = (byte)((last >= 15 ? 15 : last) << 4);
        if (last >= 15) op = Len(dst, op, last);
        Buffer.BlockCopy(src, anchor, dst, op, last);
        return op + last;
    }
}

// ---------- UnityFS bundle ----------
class UnityFs : IDisposable
{
    public class Block { public long UOff, FOff; public int USize, CSize; public ushort Flags; }
    public class Node { public long Offset, Size; public uint Flags; public string Name; }

    public readonly FileStream F;
    public uint Version;
    public string Player, Engine;
    public List<Block> Blocks = new List<Block>();
    public List<Node> Nodes = new List<Node>();
    public long Size;
    int cached = -1;
    byte[] cache = new byte[0], raw = new byte[0];

    static uint U32(byte[] b, int p) { return (uint)(b[p] << 24 | b[p + 1] << 16 | b[p + 2] << 8 | b[p + 3]); }
    static long I64(byte[] b, int p) { return (long)U32(b, p) << 32 | U32(b, p + 4); }

    string CStr()
    {
        var bytes = new List<byte>();
        int c;
        while ((c = F.ReadByte()) > 0) bytes.Add((byte)c);
        if (c < 0) throw new InvalidDataException("UnityFS: header hỏng");
        return Encoding.UTF8.GetString(bytes.ToArray());
    }

    public UnityFs(string path)
    {
        F = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 16);
        if (CStr() != "UnityFS") throw new InvalidDataException("Không phải tệp UnityFS");
        var h = new byte[24];
        F.Read(h, 0, 4);
        Version = U32(h, 0);
        Player = CStr(); Engine = CStr();
        if (F.Read(h, 0, 20) != 20) throw new InvalidDataException("UnityFS: header hỏng");
        long size = I64(h, 0);
        int csize = (int)U32(h, 8), usize = (int)U32(h, 12);
        uint flags = U32(h, 16);
        long headerEnd = F.Position;
        if (Version >= 7) headerEnd = (headerEnd + 15) & ~15L;
        F.Position = (flags & 0x80) != 0 ? size - csize : headerEnd;
        var ci = new byte[csize];
        if (F.Read(ci, 0, csize) != csize) throw new InvalidDataException("UnityFS: header hỏng");
        byte[] info;
        if ((flags & 0x3F) == 0) info = ci;
        else if ((flags & 0x3F) == 2 || (flags & 0x3F) == 3) { info = new byte[usize]; Lz4.Decode(ci, csize, info, usize); }
        else throw new InvalidDataException("UnityFS: kiểu nén không hỗ trợ");
        long start = (flags & 0x80) != 0 ? headerEnd : headerEnd + csize;
        if ((flags & 0x200) != 0) start = (start + 15) & ~15L;
        int p = 16;
        int count = (int)U32(info, p); p += 4;
        long uoff = 0, foff = start;
        for (int i = 0; i < count; i++, p += 10)
        {
            var b = new Block { UOff = uoff, FOff = foff, USize = (int)U32(info, p), CSize = (int)U32(info, p + 4),
                                Flags = (ushort)(info[p + 8] << 8 | info[p + 9]) };
            Blocks.Add(b);
            uoff += b.USize; foff += b.CSize;
        }
        Size = uoff;
        count = (int)U32(info, p); p += 4;
        for (int i = 0; i < count; i++)
        {
            var n = new Node { Offset = I64(info, p), Size = I64(info, p + 8), Flags = U32(info, p + 16) };
            p += 20;
            int e = Array.IndexOf(info, (byte)0, p);
            n.Name = Encoding.UTF8.GetString(info, p, e - p);
            p = e + 1;
            Nodes.Add(n);
        }
    }

    public byte[] ReadRaw(Block b)
    {
        if (raw.Length < b.CSize) raw = new byte[b.CSize];
        F.Position = b.FOff;
        int got = 0;
        while (got < b.CSize) { int r = F.Read(raw, got, b.CSize - got); if (r <= 0) throw new EndOfStreamException(); got += r; }
        return raw;
    }

    public byte[] Decoded(int i)
    {
        if (cached == i) return cache;
        var b = Blocks[i];
        ReadRaw(b);
        var outb = new byte[b.USize];
        int kind = b.Flags & 0x3F;
        if (kind == 0) Buffer.BlockCopy(raw, 0, outb, 0, b.USize);
        else if (kind == 2 || kind == 3) Lz4.Decode(raw, b.CSize, outb, b.USize);
        else throw new InvalidDataException("UnityFS: kiểu nén khối không hỗ trợ");
        cached = i; cache = outb;
        return outb;
    }

    public int BlockAt(long offset)
    {
        int lo = 0, hi = Blocks.Count - 1;
        while (lo < hi) { int mid = (lo + hi + 1) / 2; if (Blocks[mid].UOff <= offset) lo = mid; else hi = mid - 1; }
        return lo;
    }

    /// SHA-256 of the uncompressed data (the bundle content, independent of how it is compressed).
    public static string ContentSha(string path)
    {
        using (var fs = new UnityFs(path))
        using (var h = SHA256.Create())
        {
            for (int i = 0; i < fs.Blocks.Count; i++)
            {
                var d = fs.Decoded(i);
                h.TransformBlock(d, 0, d.Length, null, 0);
            }
            h.TransformFinalBlock(new byte[0], 0, 0);
            return BitConverter.ToString(h.Hash).Replace("-", "").ToLowerInvariant();
        }
    }

    public void Dispose() { F.Dispose(); }
}

// ---------- delta (VHDELTA1, xem tools/delta.py) ----------
static class Delta
{
    const int BlockSize = 131072;

    static byte[] Exact(Stream s, int n)
    {
        var b = new byte[n];
        int got = 0;
        while (got < n) { int r = s.Read(b, got, n - got); if (r <= 0) throw new InvalidDataException("Delta bị cắt cụt"); got += r; }
        return b;
    }

    static GZipStream Open(Stream res, out byte kind, out long size, out string sha)
    {
        var z = new GZipStream(res, CompressionMode.Decompress);
        if (Encoding.ASCII.GetString(Exact(z, 8)) != "VHDELTA1") throw new InvalidDataException("Delta không hợp lệ");
        var h = Exact(z, 9);
        kind = h[0];
        size = BitConverter.ToInt64(h, 1);
        sha = BitConverter.ToString(Exact(z, 32)).Replace("-", "").ToLowerInvariant();
        return z;
    }

    public static string ReadTarget(Stream res)
    {
        byte kind; long size; string sha;
        using (Open(res, out kind, out size, out sha)) return sha;
    }

    public static void ApplyRaw(Stream res, string source, string target)
    {
        byte kind; long size; string sha;
        using (var z = Open(res, out kind, out size, out sha))
        using (var src = File.OpenRead(source))
        using (var dst = new FileStream(target, FileMode.Create, FileAccess.Write))
        {
            if (kind != 0) throw new InvalidDataException("Delta sai loại");
            var buf = new byte[1 << 20];
            int op;
            while ((op = z.ReadByte()) != 0)
            {
                if (op == 1)
                {
                    var a = Exact(z, 16);
                    src.Position = BitConverter.ToInt64(a, 0);
                    long n = BitConverter.ToInt64(a, 8);
                    while (n > 0) { int r = src.Read(buf, 0, (int)Math.Min(buf.Length, n)); if (r <= 0) throw new EndOfStreamException(); dst.Write(buf, 0, r); n -= r; }
                }
                else if (op == 2)
                {
                    int n = BitConverter.ToInt32(Exact(z, 4), 0);
                    while (n > 0) { int r = z.Read(buf, 0, Math.Min(buf.Length, n)); if (r <= 0) throw new EndOfStreamException(); dst.Write(buf, 0, r); n -= r; }
                }
                else throw new InvalidDataException("Delta hỏng");
            }
            if (dst.Length != size) throw new InvalidDataException("Kích thước sau khi áp delta không đúng");
        }
    }

    class Out
    {
        public FileStream F;
        public SHA256 Hash = SHA256.Create();
        public List<UnityFs.Block> Blocks = new List<UnityFs.Block>();
        public byte[] Pending = new byte[BlockSize];
        public int Fill;
        public long Total;
        byte[] comp = new byte[BlockSize + BlockSize / 255 + 16];

        public void Add(byte[] data, int off, int n)
        {
            Hash.TransformBlock(data, off, n, null, 0);
            Total += n;
            while (n > 0)
            {
                int take = Math.Min(n, BlockSize - Fill);
                Buffer.BlockCopy(data, off, Pending, Fill, take);
                Fill += take; off += take; n -= take;
                if (Fill == BlockSize) Flush();
            }
        }

        public void Flush()
        {
            if (Fill == 0) return;
            int c = Lz4.Encode(Pending, Fill, comp);
            if (c < Fill) { F.Write(comp, 0, c); Blocks.Add(new UnityFs.Block { USize = Fill, CSize = c, Flags = 2 }); }
            else { F.Write(Pending, 0, Fill); Blocks.Add(new UnityFs.Block { USize = Fill, CSize = Fill, Flags = 0 }); }
            Fill = 0;
        }

        public void Verbatim(UnityFs src, int index)
        {
            Flush();
            var b = src.Blocks[index];
            var d = src.Decoded(index);
            Hash.TransformBlock(d, 0, d.Length, null, 0);
            Total += d.Length;
            F.Write(src.ReadRaw(b), 0, b.CSize);
            Blocks.Add(new UnityFs.Block { USize = b.USize, CSize = b.CSize, Flags = b.Flags });
        }
    }

    static void BE(List<byte> o, uint v) { o.Add((byte)(v >> 24)); o.Add((byte)(v >> 16)); o.Add((byte)(v >> 8)); o.Add((byte)v); }
    static void BE(List<byte> o, long v) { BE(o, (uint)(v >> 32)); BE(o, (uint)v); }

    /// Writes the Vietnamese bundle; returns the SHA-256 of its uncompressed content (= delta target).
    public static string ApplyBundle(Stream res, string source, string target)
    {
        byte kind; long size; string sha;
        using (var z = Open(res, out kind, out size, out sha))
        using (var src = new UnityFs(source))
        using (var f = new FileStream(target, FileMode.Create, FileAccess.ReadWrite, FileShare.None, 1 << 20))
        {
            if (kind != 1) throw new InvalidDataException("Delta sai loại");
            uint version = BitConverter.ToUInt32(Exact(z, 4), 0);
            Func<string> str = () => Encoding.UTF8.GetString(Exact(z, BitConverter.ToUInt16(Exact(z, 2), 0)));
            string player = str(), engine = str();
            int nodes = BitConverter.ToInt32(Exact(z, 4), 0);
            var nodeList = new List<UnityFs.Node>();
            for (int i = 0; i < nodes; i++)
            {
                var a = Exact(z, 22);
                nodeList.Add(new UnityFs.Node { Offset = BitConverter.ToInt64(a, 0), Size = BitConverter.ToInt64(a, 8),
                    Flags = BitConverter.ToUInt32(a, 16), Name = Encoding.UTF8.GetString(Exact(z, BitConverter.ToUInt16(a, 20))) });
            }
            // header (block info is written at the end: flags 0x80 | 0x40 | lz4)
            var head = new List<byte>(Encoding.UTF8.GetBytes("UnityFS\0"));
            BE(head, version);
            head.AddRange(Encoding.UTF8.GetBytes(player + "\0"));
            head.AddRange(Encoding.UTF8.GetBytes(engine + "\0"));
            int sizePos = head.Count;
            head.AddRange(new byte[20]);
            if (version >= 7) while (head.Count % 16 != 0) head.Add(0);
            f.Write(head.ToArray(), 0, head.Count);

            var o = new Out { F = f };
            var buf = new byte[1 << 20];
            int op;
            long progress = 0;
            while ((op = z.ReadByte()) != 0)
            {
                if (op == 1)
                {
                    var a = Exact(z, 16);
                    long s = BitConverter.ToInt64(a, 0), n = BitConverter.ToInt64(a, 8);
                    while (n > 0)
                    {
                        if (o.Total - progress > (50L << 20)) { progress = o.Total; Console.Write("\r  {0}%   ", o.Total * 100 / size); }
                        int bi = src.BlockAt(s);
                        var b = src.Blocks[bi];
                        if (o.Fill == 0 && s == b.UOff && n >= b.USize) { o.Verbatim(src, bi); s += b.USize; n -= b.USize; continue; }
                        if (s == b.UOff && n >= b.USize) { o.Flush(); continue; }
                        var d = src.Decoded(bi);
                        int a0 = (int)(s - b.UOff), take = (int)Math.Min(n, b.USize - a0);
                        // stop at the next source block start so it can be reused verbatim
                        o.Add(d, a0, take);
                        s += take; n -= take;
                    }
                }
                else if (op == 2)
                {
                    int n = BitConverter.ToInt32(Exact(z, 4), 0);
                    while (n > 0) { int r = z.Read(buf, 0, Math.Min(buf.Length, n)); if (r <= 0) throw new EndOfStreamException(); o.Add(buf, 0, r); n -= r; }
                }
                else throw new InvalidDataException("Delta hỏng");
                if (o.Total - progress > (50L << 20)) { progress = o.Total; Console.Write("\r  {0}%   ", o.Total * 100 / size); }
            }
            o.Flush();
            Console.WriteLine("\r  100%   ");
            o.Hash.TransformFinalBlock(new byte[0], 0, 0);
            string got = BitConverter.ToString(o.Hash.Hash).Replace("-", "").ToLowerInvariant();
            if (o.Total != size || got != sha) throw new InvalidDataException("Nội dung sau khi áp delta không khớp");

            var info = new List<byte>(new byte[16]);
            BE(info, (uint)o.Blocks.Count);
            foreach (var b in o.Blocks) { BE(info, (uint)b.USize); BE(info, (uint)b.CSize); info.Add((byte)(b.Flags >> 8)); info.Add((byte)b.Flags); }
            BE(info, (uint)nodeList.Count);
            foreach (var n in nodeList)
            {
                BE(info, n.Offset); BE(info, n.Size); BE(info, n.Flags);
                info.AddRange(Encoding.UTF8.GetBytes(n.Name)); info.Add(0);
            }
            var ib = info.ToArray();
            var ic = new byte[ib.Length + ib.Length / 255 + 16];
            int icLen = Lz4.Encode(ib, ib.Length, ic);
            f.Write(ic, 0, icLen);
            var tail = new List<byte>();
            BE(tail, f.Length); BE(tail, (uint)icLen); BE(tail, (uint)ib.Length); BE(tail, 0xC2u);
            f.Position = sizePos;
            f.Write(tail.ToArray(), 0, tail.Count);
            return sha;
        }
    }
}
