import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.util.*;

public class DecompileSingletonUsers extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        long global = Long.decode(args[0]);
        Address gaddr = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress(global);
        Set<Function> funcs = new LinkedHashSet<>();
        ReferenceIterator refs = currentProgram.getReferenceManager().getReferencesTo(gaddr);
        while (refs.hasNext()) {
            Reference r = refs.next();
            Function f = getFunctionContaining(r.getFromAddress());
            if (f != null) funcs.add(f);
        }
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        StringBuilder sb = new StringBuilder();
        for (Function f : funcs) {
            DecompileResults dr = di.decompileFunction(f, 60, monitor);
            sb.append("\n/***************************************\n * ")
              .append(f.getName()).append(" @ ").append(f.getEntryPoint())
              .append("\n ***************************************/\n");
            if (dr.decompileCompleted()) {
                sb.append(dr.getDecompiledFunction().getC());
            } else {
                sb.append("/* decompile failed: ").append(dr.getErrorMessage()).append(" */\n");
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/decomp_singleton_users.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote decomp_singleton_users.txt functions=" + funcs.size() + " chars=" + sb.length());
    }
}
