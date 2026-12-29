import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.nio.file.*;

public class DumpClassRefs extends GhidraScript {
    public void run() throws Exception {
        String in = "/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/class_refs_input.txt";
        String out = "/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/class_refs.tsv";
        Memory mem = currentProgram.getMemory();
        SymbolTable st = currentProgram.getSymbolTable();
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        StringBuilder sb = new StringBuilder();
        for (String raw : Files.readAllLines(Paths.get(in))) {
            String name = raw.trim();
            if (name.isEmpty()) continue;
            Address cls = null;
            String mangled = "_TtC8iRealPro" + name.length() + name;
            SymbolIterator it = st.getSymbols(mangled);
            while (it.hasNext()) {
                Symbol s = it.next();
                Address a = s.getAddress();
                try {
                    long q0 = mem.getLong(a);
                    Address pa = sp.getAddress(q0);
                    Symbol t = mem.contains(pa) ? st.getPrimarySymbol(pa) : null;
                    if (t != null && t.getName().equals(mangled)) { cls = a; break; }
                } catch (Exception e) { }
            }
            if (cls == null) { sb.append(name).append("\tNOT_FOUND\n"); continue; }
            long desc;
            try { desc = mem.getLong(cls.add(0x40)); } catch (Exception e) {
                sb.append(name).append("\tNO_DESC\n"); continue;
            }
            Address da = sp.getAddress(desc);
            int rel;
            try { rel = mem.getInt(da.add(0x0c)); } catch (Exception e) {
                sb.append(name).append("\tNO_ACCESSOR\n"); continue;
            }
            Address acc = da.add(0x0c + rel);
            sb.append(name).append('\t').append(cls).append('\t').append(acc);
            for (Reference r : getReferencesTo(acc)) {
                if (r.getReferenceType().isCall()) {
                    Function f = getFunctionContaining(r.getFromAddress());
                    sb.append('\t').append(f == null ? r.getFromAddress()
                                                    : f.getEntryPoint());
                }
            }
            sb.append('\n');
        }
        FileWriter fw = new FileWriter(out); fw.write(sb.toString()); fw.close();
        println("wrote " + out + " (" + sb.length() + " chars)");
    }
}
