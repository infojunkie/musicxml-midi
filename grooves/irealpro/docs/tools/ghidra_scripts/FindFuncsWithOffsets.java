import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.util.*;

public class FindFuncsWithOffsets extends GhidraScript {
    public void run() throws Exception {
        long o1 = Long.decode(getScriptArgs()[0]);
        long o2 = Long.decode(getScriptArgs()[1]);
        FunctionManager fm = currentProgram.getFunctionManager();
        Map<Function, Set<Long>> hits = new HashMap<>();
        InstructionIterator it = currentProgram.getListing().getInstructions(true);
        while (it.hasNext()) {
            Instruction insn = it.next();
            Function f = fm.getFunctionContaining(insn.getAddress());
            if (f == null) continue;
            Set<Long> s = hits.computeIfAbsent(f, k -> new HashSet<>());
            for (int opi = 0; opi < insn.getNumOperands(); opi++) {
                for (Object o : insn.getOpObjects(opi)) {
                    if (o instanceof Scalar) {
                        long v = ((Scalar)o).getUnsignedValue();
                        if (v == o1 || v == o2) s.add(v);
                    }
                }
            }
        }
        StringBuilder sb = new StringBuilder();
        for (Map.Entry<Function, Set<Long>> e : hits.entrySet()) {
            if (e.getValue().contains(o1) && e.getValue().contains(o2)) {
                Function f = e.getKey();
                boolean hasLookup = false;
                InstructionIterator fi = currentProgram.getListing()
                    .getInstructions(f.getBody(), true);
                while (fi.hasNext()) {
                    Instruction i = fi.next();
                    if (i.getMnemonicString().equalsIgnoreCase("CALL")) {
                        Address t = i.getFlows().length > 0 ? i.getFlows()[0] : null;
                        if (t != null) {
                            Function callee = fm.getFunctionAt(t);
                            if (callee != null && callee.getName().contains("100140"))
                                hasLookup = true;
                        }
                    }
                }
                sb.append(f.getName()).append(" @ ").append(f.getEntryPoint())
                  .append(hasLookup ? "  [lookup]" : "").append('\n');
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/funcs_offsets.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote funcs_offsets.txt functions=" + sb.toString().split("\n").length);
    }
}
