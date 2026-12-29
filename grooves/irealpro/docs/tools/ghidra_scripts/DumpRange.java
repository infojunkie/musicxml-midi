import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;

public class DumpRange extends GhidraScript {
    String tryString(Memory mem, Address pa) {
        try {
            byte[] buf = new byte[80];
            int n = mem.getBytes(pa, buf);
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < n; i++) {
                int c = buf[i] & 0xff;
                if (c < 32 || c >= 127) break;
                sb.append((char)c);
            }
            if (sb.length() >= 4) return sb.toString();
        } catch (Exception e) { }
        return null;
    }
    public void run() throws Exception {
        String[] args = getScriptArgs();
        long start = Long.decode(args[0]);
        int count = Integer.decode(args[1]);
        Memory mem = currentProgram.getMemory();
        SymbolTable st = currentProgram.getSymbolTable();
        FunctionManager fm = currentProgram.getFunctionManager();
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < count; i++) {
            Address a = sp.getAddress(start + i*8);
            long v = mem.getLong(a);
            String ann = "";
            Address pa = sp.getAddress(v);
            if (mem.contains(pa)) {
                Symbol s = st.getPrimarySymbol(pa);
                Function f = fm.getFunctionAt(pa);
                if (f != null) ann = " FUNC:" + f.getName();
                else if (s != null) ann = " SYM:" + s.getName();
                else { String str = tryString(mem, pa); if (str != null) ann = " STR:\"" + str + "\""; }
            }
            sb.append(String.format("%016x  %016x%s%n", start + i*8, v, ann));
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/dump_" + Long.toHexString(start) + ".txt");
        fw.write(sb.toString()); fw.close();
        println("wrote dump_" + Long.toHexString(start) + ".txt:\n" + sb);
    }
}
