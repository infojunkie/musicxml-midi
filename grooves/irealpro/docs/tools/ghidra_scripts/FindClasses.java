import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;
import java.io.*;

public class FindClasses extends GhidraScript {
    public void run() throws Exception {
        StringBuilder sb = new StringBuilder();
        SymbolTable st = currentProgram.getSymbolTable();
        Memory mem = currentProgram.getMemory();
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        for (String pat : getScriptArgs()) {
            sb.append("=== ").append(pat).append('\n');
            for (Symbol s : st.getAllSymbols(true)) {
                if (!s.getName().contains(pat)) continue;
                Address a = s.getAddress();
                if (!mem.contains(a)) continue;
                long q0 = 0;
                try { q0 = mem.getLong(a); } catch (Exception e) { }
                String extra = "";
                // A Swift class object starts with an isa pointer to its metaclass,
                // whose symbol name equals the class name.
                Symbol t = mem.contains(sp.getAddress(q0)) ? st.getPrimarySymbol(sp.getAddress(q0)) : null;
                if (t != null && t.getName().equals(s.getName())) extra = " CLASS-OBJECT";
                sb.append(s.getAddress()).append(' ').append(s.getSymbolType()).append(' ')
                  .append(s.getName()).append(extra).append('\n');
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/classes.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote classes.txt\n" + sb);
    }
}
