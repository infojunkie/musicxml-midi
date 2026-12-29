import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;

public class RefsTo extends GhidraScript {
    public void run() throws Exception {
        StringBuilder sb = new StringBuilder();
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        for (String a : getScriptArgs()) {
            Address addr = sp.getAddress(Long.decode(a));
            sb.append("REFS TO ").append(addr).append(":\n");
            for (Reference r : getReferencesTo(addr)) {
                Function f = getFunctionContaining(r.getFromAddress());
                sb.append("  ").append(r.getReferenceType()).append(" from ").append(r.getFromAddress())
                  .append(f == null ? "" : " in " + f.getName() + " @ " + f.getEntryPoint()).append('\n');
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/refs.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote refs.txt\n" + sb);
    }
}
