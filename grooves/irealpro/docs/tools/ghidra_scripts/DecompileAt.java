import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import java.io.*;

public class DecompileAt extends GhidraScript {
    public void run() throws Exception {
        DecompInterface ifc = new DecompInterface();
        ifc.toggleCCode(true);
        ifc.toggleSyntaxTree(true);
        ifc.openProgram(currentProgram);
        StringBuilder sb = new StringBuilder();
        for (String a : getScriptArgs()) {
            long off = Long.decode(a);
            Address addr = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress(off);
            Function f = getFunctionAt(addr);
            if (f == null) f = getFunctionContaining(addr);
            if (f == null) { sb.append("/* no function at ").append(a).append(" */\n"); continue; }
            sb.append("\n/***************************************\n * ").append(f.getName())
              .append(" @ ").append(f.getEntryPoint()).append("\n ***************************************/\n");
            DecompileResults res = ifc.decompileFunction(f, 120, monitor);
            if (res != null && res.decompileCompleted()) sb.append(res.getDecompiledFunction().getC());
            else sb.append("/* decompile failed: ").append(res == null ? "null" : res.getErrorMessage()).append(" */\n");
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/decomp.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote decomp.txt (" + sb.length() + " chars)");
    }
}
